import re
import logging
from django.views.decorators.http import require_GET
from django.http import JsonResponse
from django.utils import timezone
from django.shortcuts import render
from django.db import connection
from django.db.models import Avg, CharField, Max, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Concat
import random
from django.templatetags.static import static
from futfem.models import Jugadora, JugadoraPais, JugadoraPosicion, Trayectoria
from futfem.services.soccerdonna_service import actualizar_market_values
from futfem.services.jugadoras_pool import generar_pool_bingo
from futfem.utils import construir_url_imagen, formatear_nombre_corto, formatear_valor_mercado
from futfem.views.equipos import equipo_to_dict
from futfem.views.paises import pais_to_dict
from futfem.views.posiciones import posicion_to_dict

logger = logging.getLogger(__name__)


def _serializar_jugadora_listado(jugadora, trayectoria_actual):
    paises_rel = sorted(
        list(jugadora.jugadorapais_set.all()),
        key=lambda rel: not rel.es_primaria,
    )
    posiciones_rel = sorted(
        list(jugadora.jugadoraposicion_set.all()),
        key=lambda rel: not rel.es_primaria,
    )

    lista_ids_paises = [
        rel.pais.id_pais for rel in paises_rel if rel.pais
    ]
    lista_isos_paises = [
        rel.pais.iso.lower() for rel in paises_rel if rel.pais and rel.pais.iso
    ]

    lista_ids_posiciones = [
        rel.posicion.idPosicion for rel in posiciones_rel if rel.posicion
    ]
    lista_abrev_posiciones = [
        rel.posicion.abreviatura
        for rel in posiciones_rel
        if rel.posicion and rel.posicion.abreviatura
    ]
    posicion_display = (
        lista_abrev_posiciones[0] if lista_abrev_posiciones else "N/A"
    )

    retiro_val = jugadora.retiro
    if hasattr(retiro_val, "strftime") and retiro_val:
        retiro_val = retiro_val.strftime("%Y-%m-%d")

    equipo = trayectoria_actual.equipo
    relaciones_comp = list(equipo.equipocompeticion_set.all())
    rel_principal = next(
        (r for r in relaciones_comp if r.es_principal),
        relaciones_comp[0] if relaciones_comp else None,
    )
    comp = rel_principal.competicion if rel_principal else None

    return {
        "id_jugadora": jugadora.id_jugadora,
        "nombre": jugadora.Nombre,
        "apellido": jugadora.Apellidos,
        "apodo": jugadora.Apodo,
        "nacimiento": (
            jugadora.Nacimiento.strftime("%Y-%m-%d")
            if jugadora.Nacimiento
            else None
        ),
        "imagen": construir_url_imagen(jugadora.imagen),
        "retiro": retiro_val,
        "altura": jugadora.altura,
        "equipo": {
            "id": equipo.id_equipo,
            "nombre": equipo.nombre,
            "escudo": construir_url_imagen(equipo.escudo),
            "color": equipo.color,
            "id_pais": equipo.pais.id_pais if equipo.pais else None,
            "id_liga": comp.id_liga if comp else None,
        },
        "id_pais_equipo": equipo.pais.id_pais if equipo.pais else None,
        "id_liga": comp.id_liga if comp else None,
        "id_pais_liga": comp.pais_id if comp else None,
        "liga": (
            {
                "id": comp.id_liga,
                "nombre": comp.nombre,
                "id_pais": comp.pais_id,
            }
            if comp
            else None
        ),
        "nacionalidades_ids": lista_ids_paises,
        "nacionalidades_isos": lista_isos_paises,
        "posiciones_ids": lista_ids_posiciones,
        "posiciones_abrev": lista_abrev_posiciones,
        "posicion": posicion_display,
        "market_value": jugadora.market_value,
        "nombre_completo": formatear_nombre_corto(
            jugadora.Nombre,
            jugadora.Apellidos,
        ),
    }

def _serializar_candidata(jugadora):
    relaciones = list(jugadora.jugadorapais_set.all())
    pais_primario = next(
        (rel.pais_id for rel in relaciones if rel.es_primaria),
        relaciones[0].pais_id if relaciones else None,
    )
    return {
        "id": jugadora.id_jugadora,
        "nombre": formatear_nombre_corto(jugadora.Nombre, jugadora.Apellidos),
        "imagen": (
            construir_url_imagen(jugadora.imagen)
            if jugadora.imagen
            else None
        ),
        "pais": pais_primario,
        "Nacimiento": (
            jugadora.Nacimiento.strftime("%Y-%m-%d")
            if jugadora.Nacimiento
            else None
        ),
    }

def _calcular_edad(fecha_nacimiento):
    if not fecha_nacimiento:
        return None
    hoy = timezone.localdate()
    return (
        hoy.year
        - fecha_nacimiento.year
        - ((hoy.month, hoy.day) < (fecha_nacimiento.month, fecha_nacimiento.day))
    )

def _repartir_por_equipos(filas, limite, semilla=None):
    rng = random.Random(semilla)
    por_equipo = {}
    vistas = set()

    for fila in filas:
        if fila["id_jug_comp"] in vistas:
            continue
        vistas.add(fila["id_jug_comp"])
        por_equipo.setdefault(fila["equipo"], []).append(fila)

    colas = list(por_equipo.values())
    for cola in colas:
        rng.shuffle(cola)
    rng.shuffle(colas)

    resultado = []
    while colas and len(resultado) < limite:
        for cola in colas:
            if len(resultado) >= limite:
                break
            resultado.append(cola.pop())
        colas = [c for c in colas if c]

    return resultado

def _obtener_companeras_filas(id_jugadora):
    query = """
    WITH companeras_data AS (
        SELECT
            j2.jugadora AS id_jug_comp,
            j2.equipo,
            e.nombre AS nombre_equipo,
            e.escudo,
            e.color,
            j2.fecha_inicio AS inicio_comp,
            j2.fecha_fin AS fin_comp,
            j_info.Nombre,
            j_info.Apellidos,
            j_info.imagen AS foto_jugadora,
            ROW_NUMBER() OVER (
                PARTITION BY j2.equipo, j2.jugadora
                ORDER BY j2.fecha_inicio DESC
            ) AS coincidence_id
        FROM trayectoria j1
        INNER JOIN trayectoria j2
            ON j1.equipo = j2.equipo AND j1.jugadora != j2.jugadora
        INNER JOIN jugadoras j_info ON j2.jugadora = j_info.id_jugadora
        INNER JOIN equipos e ON j2.equipo = e.id_equipo
        WHERE j1.jugadora = %s
          AND j1.fecha_inicio <= COALESCE(j2.fecha_fin, CURDATE())
          AND COALESCE(j1.fecha_fin, CURDATE()) >= j2.fecha_inicio
    )
    SELECT
        id_jug_comp,
        equipo,
        nombre_equipo,
        escudo,
        color,
        inicio_comp,
        fin_comp,
        Nombre,
        Apellidos,
        foto_jugadora,
        coincidence_id
    FROM companeras_data
    ORDER BY equipo ASC, id_jug_comp ASC, coincidence_id ASC
    """
    with connection.cursor() as cursor:
        cursor.execute(query, [id_jugadora])
        columnas = [col[0] for col in cursor.description]
        return [dict(zip(columnas, row)) for row in cursor.fetchall()]

@require_GET
def jugadoras_All(request):
    trayectorias = (
        Trayectoria.objects.filter(equipo_actual=True)
        .select_related(
            "jugadora",
            "equipo",
            "equipo__pais",
        )
        .prefetch_related(
            "jugadora__jugadorapais_set__pais",
            "jugadora__jugadoraposicion_set__posicion",
            "equipo__equipocompeticion_set__competicion",
        )
        .order_by("jugadora__Apellidos")
    )

    jugadoras = []
    vistas = set()
    for tray in trayectorias:
        jug = tray.jugadora
        if not jug or not tray.equipo:
            continue
        clave = (jug.id_jugadora, tray.equipo.id_equipo)
        if clave in vistas:
            continue
        vistas.add(clave)
        jugadoras.append(_serializar_jugadora_listado(jug, tray))

    return JsonResponse({"success": jugadoras})

@require_GET
def jugadora_apodo(request):
    id_raw = request.GET.get("id_jugadora")
    if not id_raw:
        return JsonResponse({"error": "No se proporcionó id_jugadora."}, status=400)

    try:
        id_jugadora = int(id_raw)
    except ValueError:
        return JsonResponse({"error": "id_jugadora inválido."}, status=400)

    try:
        jugadora = Jugadora.objects.get(id_jugadora=id_jugadora)
    except Jugadora.DoesNotExist:
        return JsonResponse(
            {"error": "No existe una jugadora con ese ID."},
            status=404,
        )

    return JsonResponse(jugadora.Apodo or "", safe=False)


@require_GET
def jugadoraxid(request):
    id_raw = request.GET.get("id")
    try:
        id_jugadora = int(id_raw)
    except (TypeError, ValueError):
        return JsonResponse(
            {"error": "ID de jugadora no proporcionado o inválido"},
            status=400,
        )

    try:
        jugadora = Jugadora.objects.get(id_jugadora=id_jugadora)
    except Jugadora.DoesNotExist:
        return JsonResponse(
            {"error": "No se encontraron jugadoras con ese ID."},
            status=404,
        )

    nacionalidades_qs = JugadoraPais.objects.filter(
        jugadora=id_jugadora
    ).select_related("pais")
    posiciones_qs = JugadoraPosicion.objects.filter(
        jugadora=id_jugadora
    ).select_related("posicion")

    jp_principal = nacionalidades_qs.filter(es_primaria=True).first()
    todas_nacionalidades = list(
        nacionalidades_qs.values_list("pais_id", flat=True)
    )
    todas_posiciones = list(
        posiciones_qs.values_list("posicion_id", flat=True)
    )

    if jugadora.imagen:
        imagen = (
            jugadora.imagen.url
            if hasattr(jugadora.imagen, "url")
            else jugadora.imagen
        )
    else:
        imagen = static("img/predeterm.jpg")

    data = {
        "id_jugadora": jugadora.id_jugadora,
        "Nombre_Completo": f"{jugadora.Nombre} {jugadora.Apellidos}",
        "Imagen": construir_url_imagen(imagen),
        "Apodo": jugadora.Apodo,
        "Nombre": jugadora.Nombre,
        "Apellidos": jugadora.Apellidos,
        "Nacimiento": jugadora.Nacimiento,
        "Nacionalidad": jp_principal.pais.id_pais if jp_principal else None,
        "TodasNacionalidades": todas_nacionalidades,
        "PosicionesIds": todas_posiciones,
        "Retiro": jugadora.retiro,
        "Valor": jugadora.market_value,
    }
    return JsonResponse(data)


@require_GET
def jugadora_companeras(request):
    try:
        id_jugadora = int(request.GET.get("id_jugadora"))
        limite = int(request.GET.get("limite", 100))
    except (TypeError, ValueError):
        return JsonResponse({"error": "Parámetros inválidos"}, status=400)

    filas = _obtener_companeras_filas(id_jugadora)
    results = _repartir_por_equipos(filas, limite, semilla=id_jugadora)

    for item in results:
        item["Nombre_Completo"] = formatear_nombre_corto(
            item.get("Nombre", ""),
            item.get("Apellidos", ""),
        )
        item["imagen"] = (
            construir_url_imagen(item["foto_jugadora"]) or "/img/predeterm.jpg"
        )
        item["escudo"] = (
            construir_url_imagen(item["escudo"]) or "/img/predeterm.jpg"
        )

    return JsonResponse(results, safe=False)


@require_GET
def jugadora_datos(request):
    id_raw = request.GET.get("id")
    try:
        id_jugadora = int(id_raw)
    except (TypeError, ValueError):
        return JsonResponse(
            {"error": "ID de jugadora no proporcionado o inválido"},
            status=400,
        )

    try:
        jugadora = Jugadora.objects.get(id_jugadora=id_jugadora)
    except Jugadora.DoesNotExist:
        return JsonResponse(
            {"error": "No se encontraron jugadoras con ese ID."},
            status=404,
        )

    nacionalidades_qs = JugadoraPais.objects.filter(
        jugadora=jugadora
    ).select_related("pais")
    posiciones_qs = (
        JugadoraPosicion.objects.filter(jugadora=jugadora)
        .select_related("posicion")
        .order_by("-es_primaria")
    )

    jp_principal = nacionalidades_qs.filter(es_primaria=True).first()
    if not jp_principal:
        jp_principal = nacionalidades_qs.first()

    todas_nacionalidades = list(
        nacionalidades_qs.values_list("pais_id", flat=True)
    )
    todas_posiciones_ids = list(
        posiciones_qs.values_list("posicion_id", flat=True)
    )
    posiciones_lista_obj = [
        posicion_to_dict(p.posicion) for p in posiciones_qs
    ]
    todos_isos = [
        n.pais.iso.lower()
        for n in nacionalidades_qs
        if n.pais and n.pais.iso
    ]

    trayectorias = (
        Trayectoria.objects.filter(jugadora=jugadora)
        .select_related("equipo")
        .prefetch_related("equipo__equipocompeticion_set__competicion")
    )

    equipo_actual = None
    equipos_previos = []
    ligas_previas = set()
    liga_actual = None

    for tray in trayectorias:
        eq = tray.equipo
        if not eq:
            continue

        relaciones = list(eq.equipocompeticion_set.all())
        rel_principal = next(
            (r for r in relaciones if r.es_principal),
            relaciones[0] if relaciones else None,
        )
        id_liga_principal = (
            rel_principal.competicion.pk
            if rel_principal and rel_principal.competicion
            else None
        )

        if tray.equipo_actual:
            equipo_actual = eq
            liga_actual = id_liga_principal if id_liga_principal else 0
        else:
            if eq.id_equipo not in equipos_previos:
                equipos_previos.append(eq.id_equipo)
            for rel in relaciones:
                if rel.competicion:
                    ligas_previas.add(rel.competicion.pk)

    pais_principal_obj = (
        jp_principal.pais if jp_principal and jp_principal.pais else None
    )

    data = {
        "id": jugadora.id_jugadora,
        "nombre": f"{jugadora.Nombre} {jugadora.Apellidos}",
        "nombre_completo": formatear_nombre_corto(
            jugadora.Nombre,
            jugadora.Apellidos,
        ),
        "apodo": jugadora.Apodo,
        "nacionalidad": pais_to_dict(pais_principal_obj),
        "TodasNacionalidades": todas_nacionalidades,
        "pais_id": pais_principal_obj.id_pais if pais_principal_obj else None,
        "pais_iso": todos_isos,
        "pais": pais_principal_obj.id_pais if pais_principal_obj else None,
        "altura": jugadora.altura,
        "pie": jugadora.pie_habil,
        "imagen": construir_url_imagen(jugadora.imagen),
        "PosicionesIds": todas_posiciones_ids,
        "Posiciones": posiciones_lista_obj,
        "edad": _calcular_edad(jugadora.Nacimiento),
        "equipo": equipo_to_dict(equipo_actual),
        "liga": liga_actual,
        "equipos": equipos_previos,
        "ligas": list(ligas_previas),
        "Nacimiento": jugadora.Nacimiento,
        "Retiro": jugadora.retiro,
        "Valor": jugadora.market_value,
    }
    return JsonResponse({"success": data})


@require_GET
def jugadoraxnombre(request):
    query_input = (request.GET.get("nombre") or "").strip()
    if not query_input:
        return JsonResponse([], safe=False)

    palabras = re.sub(" +", " ", query_input).split(" ")

    nacionalidad_subquery = (
        JugadoraPais.objects.filter(
            jugadora=OuterRef("pk"),
            es_primaria=True,
        )
        .values("pais__iso")[:1]
    )

    queryset = Jugadora.objects.annotate(
        nombre_completo=Concat(
            "Nombre",
            Value(" "),
            "Apellidos",
            output_field=CharField(),
        ),
        nacionalidad_iso=Subquery(nacionalidad_subquery),
    )

    for palabra in palabras:
        queryset = queryset.filter(
            Q(nombre_completo__icontains=palabra)
            | Q(Apodo__icontains=palabra)
        )

    jugadoras = list(queryset[:10])
    if not jugadoras:
        return JsonResponse([], safe=False)

    data = [
        {
            "id_jugadora": j.id_jugadora,
            "Nombre_Completo": formatear_nombre_corto(j.Nombre, j.Apellidos),
            "imagen": (
                construir_url_imagen(j.imagen)
                if j.imagen
                else "/static/img/predeterm.png"
            ),
            "Nacimiento": (
                j.Nacimiento.strftime("%Y-%m-%d") if j.Nacimiento else ""
            ),
            "Apodo": j.Apodo or "",
            "nacionalidad": j.nacionalidad_iso or "",
        }
        for j in jugadoras
    ]
    return JsonResponse(data, safe=False)


@require_GET
def jugadora_trayectoria(request):
    id_raw = request.GET.get("id")
    if not id_raw:
        return JsonResponse(
            {"error": "ID de jugadora no proporcionado"},
            status=400,
        )

    try:
        id_jugadora = int(id_raw)
    except ValueError:
        return JsonResponse(
            {"error": "ID de jugadora inválido"},
            status=400,
        )

    trayectorias = (
        Trayectoria.objects.filter(jugadora_id=id_jugadora)
        .select_related("equipo", "jugadora")
        .prefetch_related("equipo__equipocompeticion_set__competicion")
        .order_by("fecha_inicio")
    )

    data = []
    for tray in trayectorias:
        equipo = tray.equipo
        jug = tray.jugadora
        relaciones = (
            list(equipo.equipocompeticion_set.all()) if equipo else []
        )
        rel_principal = next(
            (r for r in relaciones if r.es_principal),
            relaciones[0] if relaciones else None,
        )
        id_liga_principal = (
            rel_principal.competicion.pk
            if rel_principal and rel_principal.competicion
            else None
        )

        data.append({
            "trayectoria_id": tray.id,
            "jugadora": jug.id_jugadora if jug else None,
            "equipo": equipo.id_equipo if equipo else None,
            "color": equipo.color if equipo else None,
            "fecha_inicio": tray.fecha_inicio,
            "fecha_fin": tray.fecha_fin,
            "imagen": construir_url_imagen(tray.imagen),
            "equipo_actual": tray.equipo_actual,
            "escudo": (
                construir_url_imagen(equipo.escudo)
                if equipo and equipo.escudo
                else None
            ),
            "liga": id_liga_principal,
            "competiciones": [
                r.competicion.pk for r in relaciones if r.competicion
            ],
            "nombre": equipo.nombre if equipo else None,
            "ImagenJugadora": (
                construir_url_imagen(jug.imagen)
                if jug and jug.imagen
                else None
            ),
            "club": equipo.id_equipo if equipo else None,
            "lat": equipo.latitud if equipo else None,
            "long": equipo.longitud if equipo else None,
        })

    return JsonResponse(data, safe=False)

@require_GET
def jugadora_pais(request):
    id_raw = (request.GET.get("id") or "").strip()
    if not id_raw:
        return JsonResponse(
            {"error": "ID de jugadora no proporcionado"},
            status=400,
        )

    try:
        id_jugadora = int(id_raw)
    except ValueError:
        return JsonResponse(
            {"error": "ID de jugadora inválido"},
            status=400,
        )

    try:
        jugadora = Jugadora.objects.get(id_jugadora=id_jugadora)
    except Jugadora.DoesNotExist:
        return JsonResponse(
            {"error": "No se encontró ninguna jugadora con ese ID"},
            status=404,
        )

    relaciones_pais = list(
        JugadoraPais.objects.filter(jugadora=jugadora).select_related("pais")
    )
    relacion_principal = next(
        (rel for rel in relaciones_pais if rel.es_primaria),
        None,
    )
    pais_id = (
        relacion_principal.pais.id_pais
        if relacion_principal and relacion_principal.pais
        else None
    )
    todas_nacionalidades = [rel.pais_id for rel in relaciones_pais]

    return JsonResponse({
        "Pais": pais_id,
        "NCompleto": f"{jugadora.Nombre} {jugadora.Apellidos}",
        "TodasNacionalidades": todas_nacionalidades,
    })


@require_GET
def jugadora_aleatoria(request):
    try:
        nacionalidades = [
            int(x) for x in request.GET.getlist("nacionalidades[]")
        ]
        equipos = [int(x) for x in request.GET.getlist("equipos[]")]
        ligas = [int(x) for x in request.GET.getlist("ligas[]")]
    except ValueError:
        return JsonResponse({"error": "Parámetros inválidos"}, status=400)

    jugadoras_finales = {}
    base_qs = Jugadora.objects.prefetch_related("jugadorapais_set")

    def cubrir_criterio(lista_ids, campo_filtro):
        for valor_id in lista_ids:
            filtro = {campo_filtro: valor_id}
            if campo_filtro == "jugadorapais__pais":
                filtro["jugadorapais__es_primaria"] = True

            candidatas = list(base_qs.filter(**filtro).distinct())
            seleccionadas = (
                random.sample(candidatas, min(len(candidatas), 2))
                if candidatas
                else []
            )
            for jug in seleccionadas:
                if jug.id_jugadora not in jugadoras_finales:
                    jugadoras_finales[jug.id_jugadora] = _serializar_candidata(
                        jug
                    )

    if nacionalidades:
        cubrir_criterio(nacionalidades, "jugadorapais__pais")
    if equipos:
        cubrir_criterio(equipos, "trayectoria__equipo")
    if ligas:
        cubrir_criterio(
            ligas,
            "trayectoria__equipo__equipocompeticion__competicion",
        )

    if len(jugadoras_finales) < 20:
        filtros_q = Q()
        if nacionalidades:
            filtros_q |= Q(
                jugadorapais__pais__in=nacionalidades,
                jugadorapais__es_primaria=True,
            )
        if equipos:
            filtros_q |= Q(trayectoria__equipo__in=equipos)
        if ligas:
            filtros_q |= Q(
                trayectoria__equipo__equipocompeticion__competicion__in=ligas
            )

        if filtros_q:
            candidatas_extras = [
                jug
                for jug in base_qs.filter(filtros_q).distinct()
                if jug.id_jugadora not in jugadoras_finales
            ]
            extras = (
                random.sample(
                    candidatas_extras,
                    min(len(candidatas_extras), 15),
                )
                if candidatas_extras
                else []
            )
            for jug in extras:
                jugadoras_finales[jug.id_jugadora] = _serializar_candidata(
                    jug
                )

    resultado = list(jugadoras_finales.values())
    random.shuffle(resultado)
    return JsonResponse(resultado[:30], safe=False)

@require_GET
def jugadoras_pool(request):
    try:
        nacionalidades = list(
            dict.fromkeys(
                int(x) for x in request.GET.getlist("nacionalidades[]")
            )
        )
        equipos = list(
            dict.fromkeys(int(x) for x in request.GET.getlist("equipos[]"))
        )
        ligas = list(
            dict.fromkeys(int(x) for x in request.GET.getlist("ligas[]"))
        )
    except (ValueError, TypeError):
        return JsonResponse({"error": "Parámetros inválidos"}, status=400)

    parametros = {
        "nacionalidades": sorted(nacionalidades),
        "equipos": sorted(equipos),
        "ligas": sorted(ligas),
        "version": 2,
    }

    pool_guardado = request.session.get("bingo_jugadoras_pool")
    parametros_guardados = request.session.get(
        "bingo_jugadoras_pool_parametros"
    )
    if pool_guardado and parametros_guardados == parametros:
        return JsonResponse(pool_guardado, safe=False)

    resultado = generar_pool_bingo(nacionalidades, equipos, ligas)

    request.session["bingo_jugadoras_pool"] = resultado
    request.session["bingo_jugadoras_pool_parametros"] = parametros
    request.session.modified = True

    return JsonResponse(resultado, safe=False)

@require_GET
def jugadoras_por_equipo_y_temporada(request):
    equipo_raw = request.GET.get("equipo")
    temporada = request.GET.get("temporada")

    if not equipo_raw:
        return JsonResponse(
            {"success": [], "error": "Falta el equipo"},
            status=400,
        )

    try:
        equipo_id = int(equipo_raw)
    except ValueError:
        return JsonResponse(
            {"success": [], "error": "Equipo inválido"},
            status=400,
        )

    sql_filtro_temporada = ""
    params = [equipo_id]

    if temporada:
        if temporada == "actual":
            sql_filtro_temporada = " AND tc.equipo_actual = 1 "
        else:
            try:
                temporada_int = int(temporada)
            except ValueError:
                return JsonResponse(
                    {"success": [], "error": "Temporada inválida"},
                    status=400,
                )
            sql_filtro_temporada = """
                AND tc.fecha_inicio <= %s
                AND (tc.fecha_fin >= %s OR tc.equipo_actual = 1)
            """
            params.extend([
                f"{temporada_int}-12-31",
                f"{temporada_int}-01-01",
            ])

    query = f"""
        SELECT
            j.id_jugadora,
            j.Nombre,
            j.Apellidos,
            j.Apodo,
            j.Nacimiento,
            j.imagen,
            j.retiro,
            j.market_value,
            j.altura,
            tc.fecha_inicio,
            tc.fecha_fin,
            tc.equipo_actual,
            e_act.id_equipo,
            e_act.nombre,
            e_act.escudo,
            e_act.color,
            ec.id_competicion,
            l.logo AS liga_logo,
            GROUP_CONCAT(DISTINCT jp.pais ORDER BY jp.es_primaria DESC) AS ids_paises,
            GROUP_CONCAT(DISTINCT p.iso ORDER BY jp.es_primaria DESC) AS isos_paises,
            GROUP_CONCAT(DISTINCT pos.idPosicion ORDER BY jpos.es_primaria DESC) AS ids_posiciones,
            GROUP_CONCAT(DISTINCT pos.abreviatura ORDER BY jpos.es_primaria DESC) AS abrev_posiciones,
            GROUP_CONCAT(DISTINCT pos.nombre ORDER BY jpos.es_primaria DESC) AS nombres_posiciones
        FROM trayectoria tc
        JOIN jugadoras j ON j.id_jugadora = tc.jugadora
        LEFT JOIN trayectoria tca
            ON tca.jugadora = j.id_jugadora AND tca.equipo_actual = 1
        LEFT JOIN equipos e_act ON tca.equipo = e_act.id_equipo
        LEFT JOIN (
            SELECT id_equipo, MIN(id_competicion) AS id_competicion
            FROM equipo_competicion
            WHERE es_principal = 1
            GROUP BY id_equipo
        ) ec ON ec.id_equipo = e_act.id_equipo
        LEFT JOIN ligas l ON l.id_liga = ec.id_competicion
        LEFT JOIN `jugadora-pais` jp ON jp.jugadora = j.id_jugadora
        LEFT JOIN `paises` p ON jp.pais = p.id_pais
        LEFT JOIN `jugadora-posicion` jpos ON jpos.jugadora = j.id_jugadora
        LEFT JOIN `posiciones` pos ON jpos.posicion = pos.idPosicion
        WHERE tc.equipo = %s
        {sql_filtro_temporada}
        GROUP BY j.id_jugadora, tc.fecha_inicio
        ORDER BY j.market_value DESC
    """

    with connection.cursor() as cursor:
        cursor.execute(query, params)
        filas = cursor.fetchall()

    resultado = []
    for fila in filas:
        lista_ids_paises = (
            [int(x) for x in fila[18].split(",")] if fila[18] else []
        )
        lista_isos_paises = (
            [x.lower() for x in fila[19].split(",")] if fila[19] else []
        )
        lista_ids_posiciones = (
            [int(x) for x in fila[20].split(",")] if fila[20] else []
        )
        lista_abrev_posiciones = fila[21].split(",") if fila[21] else []

        es_retirada = fila[12] is None
        escudo_path = fila[14] if fila[14] else "static/img/equipo-predeterm.svg"

        equipo_obj = {
            "id": fila[12],
            "nombre": "Retirada" if es_retirada else fila[13],
            "escudo": (
                "static/img/retirada.svg"
                if es_retirada
                else construir_url_imagen(escudo_path)
            ),
            "color": fila[15] if fila[15] else "#808080",
            "liga_id": fila[16],
            "liga_logo": (
                "static/img/retirada.svg"
                if es_retirada
                else construir_url_imagen(fila[17])
            ),
        }

        resultado.append({
            "id_jugadora": fila[0],
            "nombre": fila[1],
            "apellido": fila[2],
            "apodo": fila[3],
            "nombre_completo": formatear_nombre_corto(fila[1], fila[2]),
            "nacimiento": fila[4].strftime("%Y-%m-%d") if fila[4] else None,
            "imagen": construir_url_imagen(fila[5]),
            "retiro": fila[6],
            "market_value": fila[7],
            "altura": fila[8],
            "equipo": equipo_obj,
            "PosicionesIds": lista_ids_posiciones,
            "TodasNacionalidades": lista_ids_paises,
            "pais_iso": lista_isos_paises,
            "trayectoria": {
                "inicio": str(fila[9]) if fila[9] else None,
                "fin": (
                    str(fila[10]) if (fila[10] and fila[11] == 0) else "act"
                ),
                "actual": bool(fila[11]),
            },
            "nacionalidades_ids": lista_ids_paises,
            "nacionalidades_isos": lista_isos_paises,
            "posiciones_ids": lista_ids_posiciones,
            "posiciones_abrev": lista_abrev_posiciones,
            "posicion": (
                lista_abrev_posiciones[0] if lista_abrev_posiciones else "N/A"
            ),
        })

    return JsonResponse({"success": resultado})


@require_GET
def api_random_player(request):
    candidatas = list(Jugadora.objects.filter(market_value__isnull=False))
    if not candidatas:
        return JsonResponse(
            {"error": "No hay jugadoras con market value"},
            status=404,
        )

    jugadora = random.choice(candidatas)
    return JsonResponse({
        "id": jugadora.id_jugadora,
        "nombre": formatear_nombre_corto(jugadora.Nombre, jugadora.Apellidos),
        "market_value": jugadora.market_value,
        "imagen": (
            construir_url_imagen(jugadora.imagen)
            if jugadora.imagen
            else None
        ),
    })


@require_GET
def reporte_valores_mercado(request):
    actualizado = False
    resumen_update = None

    if request.GET.get("update") == "true":
        try:
            resumen_update = actualizar_market_values(delay_segundos=1)
            actualizado = True
        except Exception:
            logger.exception("Error actualizando valores de mercado en reporte")

    stats = Jugadora.objects.aggregate(
        valor_total=Sum("market_value"),
        valor_medio=Avg("market_value"),
        valor_maximo=Max("market_value"),
    )

    jugadoras = list(
        Jugadora.objects.exclude(market_value__isnull=True).order_by(
            "-market_value"
        )
    )
    for jug in jugadoras:
        jug.imagen_url = construir_url_imagen(jug.imagen)
        jug.market_value_formateado = formatear_valor_mercado(jug.market_value)

    context = {
        "jugadoras": jugadoras,
        "stats": stats,
        "actualizado": actualizado,
        "resumen_update": resumen_update,
    }
    return render(request, "futfem/reporte_valores.html", context)