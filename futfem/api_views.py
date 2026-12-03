from webbrowser import get
from django.core.cache import cache
from django.db.models import Sum, Avg, Max
from .services.soccerdonna_service import actualizar_market_values
import json, random, pycountry
from django.utils import timezone
from .utils import construir_url_imagen, formatear_valor_mercado
from django.http import JsonResponse
from django.db import connection, IntegrityError
from django.db.models import Q, CharField, F, Value, CharField, OuterRef, Subquery
from django.db.models.functions import Concat
from django.db.models.functions import Concat
from datetime import date, datetime
from .models import EquipoFormacion, EquipoTrofeo, EquipoCompeticion, Jugadora, JugadoraPosicion, Posicion, Trayectoria, Equipo, Pais, Competicion, Trofeo, JugadoraPais
from random import shuffle
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_exempt
from bs4 import BeautifulSoup
import requests, re
# Create your views here.
def parse_temporada(temporada_str):
    año_actual = datetime.now().year

    if "-" in temporada_str:
        inicio, fin = temporada_str.split("-")
        inicio = int(inicio)

        if fin.lower() == "act":
            fin = año_actual
        else:
            # soporta 21-22 y 2021-2022
            fin = int("20" + fin) if len(fin) == 2 else int(fin)
    else:
        inicio = fin = int(temporada_str)

    return inicio, fin

def restar_anios(fecha, anios):
    """Resta años a una fecha, tolerando el 29 de febrero."""
    try:
        return fecha.replace(year=fecha.year - anios)
    except ValueError:
        return fecha.replace(year=fecha.year - anios, day=28)

def formatear_nombre_corto(nombre_str, apellidos_str):
    # 1. Procesar Nombre (siempre la primera palabra)
    nombre = nombre_str.split()[0] if nombre_str else ""
    
    # 2. Procesar Apellidos con lógica de partículas (van, de, la, etc.)
    if not apellidos_str:
        return nombre.strip()
        
    palabras = apellidos_str.split()
    resultado_apellido = []
    
    for i, palabra in enumerate(palabras):
        resultado_apellido.append(palabra)
        # Si la palabra actual empieza con Mayúscula, paramos ahí.
        # Esto capturará "van der" (minúsculas) y se detendrá en "Gragt" (mayúscula).
        if palabra[0].isupper():
            break
            
    apellido_final = " ".join(resultado_apellido)
    return f"{nombre} {apellido_final}".strip()
#################################################################################################
######################################JUGADORAS##################################################
#################################################################################################
def jugadoras_All(request):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                j.id_jugadora, -- 0
                j.Nombre,      -- 1
                j.Apellidos,   -- 2
                j.Apodo,       -- 3
                j.Nacimiento,  -- 4
                j.imagen,      -- 5
                j.retiro,      -- 6
                -- Datos del equipo
                e.id_equipo,   -- 7
                e.nombre AS nombre_equipo, -- 8
                e.escudo,      -- 9
                e.color,       -- 10
                e.id_pais AS id_pais_equipo, -- 11
                -- Datos de la Liga / Competición
                c.id_liga AS id_liga,       -- 12
                c.nombre AS nombre_liga,     -- 13
                c.pais AS id_pais_liga,      -- 14
                -- Nacionalidades
                GROUP_CONCAT(DISTINCT jp.pais ORDER BY jp.es_primaria DESC) AS ids_paises, -- 15
                GROUP_CONCAT(DISTINCT p.iso ORDER BY jp.es_primaria DESC) AS isos_paises,   -- 16
                -- Posiciones
                GROUP_CONCAT(DISTINCT pos.idPosicion ORDER BY jpos.es_primaria DESC) AS ids_posiciones, -- 17
                GROUP_CONCAT(DISTINCT pos.abreviatura ORDER BY jpos.es_primaria DESC) AS abrev_posiciones, -- 18
                j.market_value AS valor, -- 19
                j.altura       -- 20 (NUEVO)
            FROM jugadoras j
            INNER JOIN trayectoria t ON t.jugadora = j.id_jugadora AND t.equipo_actual = TRUE
            INNER JOIN equipos e ON t.equipo = e.id_equipo
            LEFT JOIN equipo_competicion ec ON ec.id_equipo = e.id_equipo AND ec.es_principal = TRUE
            LEFT JOIN ligas c ON ec.id_competicion = c.id_liga
            LEFT JOIN `jugadora-pais` jp ON jp.jugadora = j.id_jugadora
            LEFT JOIN `paises` p ON jp.pais = p.id_pais
            LEFT JOIN `jugadora-posicion` jpos ON jpos.jugadora = j.id_jugadora
            LEFT JOIN `posiciones` pos ON jpos.posicion = pos.idPosicion
            GROUP BY j.id_jugadora, e.id_equipo, c.id_liga, c.pais
            ORDER BY j.Apellidos;
        """)
        filas = cursor.fetchall()

    jugadoras = []
    for fila in filas:
        # 1. Procesar nacionalidades (Índices 15 y 16)
        lista_ids_paises = [int(x) for x in fila[15].split(',')] if fila[15] else []
        lista_isos_paises = [x.lower() for x in fila[16].split(',')] if fila[16] else []

        # 2. Procesar posiciones (Índices 17 y 18)
        lista_ids_posiciones = [int(x) for x in fila[17].split(',')] if fila[17] else []
        lista_abrev_posiciones = [x for x in fila[18].split(',')] if fila[18] else []
        
        # Posición principal
        posicion_display = lista_abrev_posiciones[0] if lista_abrev_posiciones else "N/A"

        # Tratamiento seguro de retiro por si viene como objeto datetime/date
        retiro_val = fila[6]
        if hasattr(retiro_val, 'strftime') and retiro_val:
            retiro_val = retiro_val.strftime("%Y-%m-%d")

        jugadoras.append({
            "id_jugadora": fila[0],
            "nombre": fila[1],
            "apellido": fila[2],
            "apodo": fila[3],
            "nacimiento": fila[4].strftime("%Y-%m-%d") if fila[4] else None,
            "imagen": construir_url_imagen(fila[5]),
            "retiro": retiro_val,
            "altura": fila[20],  # Se incluye el campo de altura
            "equipo": {
                "id": fila[7],
                "nombre": fila[8],
                "escudo": construir_url_imagen(fila[9]),
                "color": fila[10],
                "id_pais": fila[11],
                "id_liga": fila[12]
            },
            "id_pais_equipo": fila[11],
            "id_liga": fila[12],
            "id_pais_liga": fila[14],
            "liga": {
                "id": fila[12],
                "nombre": fila[13],
                "id_pais": fila[14]
            } if fila[12] else None,
            "nacionalidades_ids": lista_ids_paises,
            "nacionalidades_isos": lista_isos_paises,
            "posiciones_ids": lista_ids_posiciones,
            "posiciones_abrev": lista_abrev_posiciones,
            "posicion": posicion_display,
            "market_value": fila[19],
            "nombre_completo": formatear_nombre_corto(fila[1], fila[2])
        })
    
    return JsonResponse({"success": jugadoras})

def jugadora_apodo(request):
    id_jugadora = request.GET.get("id_jugadora")

    if not id_jugadora:
        return JsonResponse({"error": "No se proporcionó id_jugadora."}, status=400)

    try:
        id_jugadora = int(id_jugadora)
    except ValueError:
        return JsonResponse({"error": "id_jugadora inválido."}, status=400)

    # Buscar la jugadora
    try:
        jugadora = Jugadora.objects.get(id_jugadora=id_jugadora)
    except Jugadora.DoesNotExist:
        return JsonResponse({"error": "No existe una jugadora con ese ID."}, status=404)

    # Obtener el apodo (si es null → devolver cadena vacía)
    apodo = jugadora.Apodo if jugadora.Apodo else ""

    return JsonResponse(apodo, safe=False)

def jugadoraxid(request):
    id_jugadora = request.GET.get('id')
    
    try:
        id_jugadora = int(id_jugadora)
    except (TypeError, ValueError):
        return JsonResponse({"error": "ID de jugadora no proporcionado o inválido"}, status=400)

    try:
        j = Jugadora.objects.get(id_jugadora=id_jugadora)
        nacionalidades_qs = JugadoraPais.objects.filter(jugadora=id_jugadora).select_related('pais')
        posiciones_qs = JugadoraPosicion.objects.filter(jugadora=id_jugadora).select_related('posicion')
        jp_principal = nacionalidades_qs.filter(es_primaria=True).first()
        todas_nacionalidades = list(nacionalidades_qs.values_list('pais_id', flat=True))
        todas_posiciones = list(posiciones_qs.values_list('posicion', flat=True))
    except Jugadora.DoesNotExist:
        return JsonResponse({"error": "No se encontraron jugadoras con ese ID."}, status=404)

    # Si no hay imagen, usar predeterminada
    if j.imagen:
        imagen = j.imagen.url if hasattr(j.imagen, 'url') else j.imagen
    else:
        from django.templatetags.static import static
        imagen = static('img/predeterm.jpg')

    data = {
        "id_jugadora": j.id_jugadora,
        "Nombre_Completo": f"{j.Nombre} {j.Apellidos}",
        "Imagen": construir_url_imagen(imagen),
        "Apodo": j.Apodo,
        "Nombre": j.Nombre,
        "Apellidos": j.Apellidos,
        "Nacimiento": j.Nacimiento,
        "Nacionalidad": jp_principal.pais.id_pais if jp_principal else None,
        "TodasNacionalidades": todas_nacionalidades,
        "PosicionesIds": todas_posiciones,
        "Retiro": j.retiro,
        "Valor": j.market_value
    }

    return JsonResponse(data)

import random

def jugadora_companeras(request):
    try:
        id_jugadora = int(request.GET.get('id_jugadora'))
        limite = int(request.GET.get('limite', 100))
    except (TypeError, ValueError):
        return JsonResponse({"error": "Parámetros inválidos"}, status=400)

    query = """
    WITH companeras_data AS (
        SELECT 
            j2.jugadora as id_jug_comp,
            j2.equipo,
            e.nombre as nombre_equipo,
            e.escudo,
            e.color,
            j2.fecha_inicio as inicio_comp,
            j2.fecha_fin as fin_comp,
            j_info.Nombre,
            j_info.Apellidos,
            j_info.imagen as foto_jugadora,
            ROW_NUMBER() OVER (
                PARTITION BY j2.equipo, j2.jugadora 
                ORDER BY j2.fecha_inicio DESC
            ) as coincidence_id
        FROM trayectoria j1
        INNER JOIN trayectoria j2 ON j1.equipo = j2.equipo AND j1.jugadora != j2.jugadora
        INNER JOIN jugadoras j_info ON j2.jugadora = j_info.id_jugadora
        INNER JOIN equipos e ON j2.equipo = e.id_equipo
        WHERE j1.jugadora = %s
          AND j1.fecha_inicio <= COALESCE(j2.fecha_fin, CURDATE())
          AND COALESCE(j1.fecha_fin, CURDATE()) >= j2.fecha_inicio
    )
    SELECT * FROM companeras_data
    ORDER BY equipo ASC, id_jug_comp ASC, coincidence_id ASC
    """

    with connection.cursor() as cursor:
        cursor.execute(query, [id_jugadora])
        columnas = [col[0] for col in cursor.description]
        filas = [dict(zip(columnas, row)) for row in cursor.fetchall()]

    results = repartir_por_equipos(filas, limite, semilla=id_jugadora)

    for r in results:
        r['Nombre_Completo'] = formatear_nombre_corto(r.get('Nombre', ''), r.get('Apellidos', ''))
        r['imagen'] = construir_url_imagen(r['foto_jugadora']) or '/img/predeterm.jpg'
        r['escudo'] = construir_url_imagen(r['escudo']) or '/img/predeterm.jpg'

    return JsonResponse(results, safe=False)


def repartir_por_equipos(filas, limite, semilla=None):
    """
    Devuelve hasta `limite` compañeras sacando por turnos una de cada equipo
    (equipos distintos primero) y sin repetir jugadora.
    """
    rng = random.Random(semilla)  # misma jugadora -> mismo resultado

    por_equipo = {}
    vistas = set()
    for f in filas:
        if f['id_jug_comp'] in vistas:      # una misma compañera solo una vez
            continue
        vistas.add(f['id_jug_comp'])
        por_equipo.setdefault(f['equipo'], []).append(f)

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

def jugadora_datos(request):
    id_jugadora = request.GET.get('id')

    try:
        id_jugadora = int(id_jugadora)
    except (TypeError, ValueError):
        return JsonResponse({"error": "ID de jugadora no proporcionado o inválido"}, status=400)

    try:
        j = Jugadora.objects.get(id_jugadora=id_jugadora)
        nacionalidades_qs = JugadoraPais.objects.filter(jugadora=id_jugadora).select_related('pais')
        posiciones_qs = JugadoraPosicion.objects.filter(jugadora=j).select_related('posicion').order_by('-es_primaria')
        
        jp_principal = nacionalidades_qs.filter(es_primaria=True).first()
        # Fallback por si no hay ninguna marcada como primaria, tomar la primera registrada
        if not jp_principal and nacionalidades_qs.exists():
            jp_principal = nacionalidades_qs.first()

        todas_nacionalidades = list(nacionalidades_qs.values_list('pais_id', flat=True))
        todas_posiciones_ids = list(posiciones_qs.values_list('posicion_id', flat=True))
        posiciones_lista_obj = [posicion_to_dict(p.posicion) for p in posiciones_qs]
        todos_isos = [n.pais.iso.lower() for n in nacionalidades_qs if n.pais and n.pais.iso]
    except Jugadora.DoesNotExist:
        return JsonResponse({"error": "No se encontraron jugadoras con ese ID."}, status=404)

    # Calcular edad
    hoy = date.today()
    edad = hoy.year - j.Nacimiento.year - ((hoy.month, hoy.day) < (j.Nacimiento.month, j.Nacimiento.day))

    # 🟢 Cargar trayectorias junto con el equipo y sus competiciones asociadas
    trayectorias = Trayectoria.objects.filter(jugadora=j)\
        .select_related('equipo')\
        .prefetch_related('equipo__equipocompeticion_set__competicion')

    equipo_actual = None
    equipos_previos = []
    ligas_previas = set()  # Usamos un conjunto para evitar IDs duplicados
    liga_actual = None

    for t in trayectorias:
        eq = t.equipo
        if not eq:
            continue

        # Obtenemos las competiciones asociadas a este equipo
        relaciones = eq.equipocompeticion_set.all()
        rel_principal = next((r for r in relaciones if r.es_principal), relaciones[0] if relaciones else None)
        id_liga_principal = rel_principal.competicion.pk if (rel_principal and rel_principal.competicion) else None

        if t.equipo_actual:
            equipo_actual = eq
            liga_actual = id_liga_principal if id_liga_principal else 0
        else:
            if eq.id_equipo not in equipos_previos:
                equipos_previos.append(eq.id_equipo)
            
            # Agregamos todas las competiciones jugadas por este equipo previo
            for rel in relaciones:
                if rel.competicion:
                    ligas_previas.add(rel.competicion.pk)

    # Objeto país completo de la nacionalidad principal
    pais_principal_obj = jp_principal.pais if (jp_principal and jp_principal.pais) else None

    data = {
        "id": j.id_jugadora,
        "nombre": f"{j.Nombre} {j.Apellidos}",
        "nombre_completo": formatear_nombre_corto(j.Nombre, j.Apellidos),
        "apodo": j.Apodo,
        "nacionalidad": pais_to_dict(pais_principal_obj),
        "TodasNacionalidades": todas_nacionalidades,
        "pais_id": pais_principal_obj.id_pais if pais_principal_obj else None,
        "pais_iso": todos_isos,
        "pais": pais_principal_obj.id_pais if pais_principal_obj else None,
        "altura": j.altura,
        "pie": j.pie_habil,
        "imagen": construir_url_imagen(j.imagen),
        "PosicionesIds": todas_posiciones_ids,
        "Posiciones": posiciones_lista_obj,
        "edad": edad,
        "equipo": equipo_to_dict(equipo_actual),
        "liga": liga_actual,
        "equipos": equipos_previos,
        "ligas": list(ligas_previas),  # Convertimos el conjunto a lista para la respuesta JSON
        "Nacimiento": j.Nacimiento,
        "Retiro": j.retiro,
        "Valor": j.market_value
    }

    return JsonResponse({"success": data})

def jugadoraxnombre(request):
    query_input = request.GET.get('nombre', '').strip()
    if not query_input:
        return JsonResponse([], safe=False)

    # 1. Normalizamos espacios
    query_input = re.sub(' +', ' ', query_input)

    # 2. Dividimos por palabras
    palabras = query_input.split(' ')

    # 3. Subquery para obtener el ISO de la nacionalidad primaria
    nacionalidad_subquery = JugadoraPais.objects.filter(
        jugadora=OuterRef('pk'),
        es_primaria=True
    ).values('pais__iso')[:1]

    # 4. Creamos el campo anotado para buscar
    queryset = Jugadora.objects.annotate(
        nombre_completo=Concat(
            'Nombre',
            Value(' '),
            'Apellidos',
            output_field=CharField()
        ),
        nacionalidad_iso=Subquery(nacionalidad_subquery)
    )

    # 5. Filtramos por las palabras de búsqueda
    for palabra in palabras:
        queryset = queryset.filter(
            Q(nombre_completo__icontains=palabra) |
            Q(Apodo__icontains=palabra)
        )

    # 6. Solo pedimos los campos necesarios
    jugadoras = queryset.only(
        'id_jugadora',
        'Nombre',
        'Apellidos',
        'imagen',
        'Nacimiento',
        'Apodo'
    )[:10]

    if not jugadoras.exists():
        return JsonResponse([], safe=False)

    # 7. Construimos la respuesta
    data = [{
        'id_jugadora': j.id_jugadora,
        'Nombre_Completo': formatear_nombre_corto(
            j.Nombre,
            j.Apellidos
        ),
        'imagen': construir_url_imagen(j.imagen)
            if j.imagen
            else '/static/img/predeterm.png',
        'Nacimiento': j.Nacimiento.strftime("%Y-%m-%d")
            if j.Nacimiento else "",
        'Apodo': j.Apodo or "",
        'nacionalidad': j.nacionalidad_iso or "",
    } for j in jugadoras]

    return JsonResponse(data, safe=False)

def jugadora_trayectoria(request):
    id_jugadora = request.GET.get('id')

    if not id_jugadora:
        return JsonResponse({'error': 'ID de jugadora no proporcionado'}, status=400)

    try:
        id_jugadora = int(id_jugadora)
    except ValueError:
        return JsonResponse({'error': 'ID de jugadora inválido'}, status=400)

    # Cambiamos select_related('equipo__liga') por prefetch_related de las competiciones del equipo
    trayectorias = Trayectoria.objects.filter(
        jugadora_id=id_jugadora
    ).select_related('equipo', 'jugadora') \
     .prefetch_related('equipo__equipocompeticion_set__competicion') \
     .order_by('fecha_inicio')

    data = []
    for t in trayectorias:
        equipo = t.equipo
        jug = t.jugadora

        escudo = equipo.escudo if equipo.escudo else None
        imagen_jugadora = jug.imagen if jug.imagen else None

        # 🟢 Obtenemos las competiciones del equipo cargadas en memoria
        relaciones = equipo.equipocompeticion_set.all() if equipo else []
        
        # Buscamos la principal o tomamos la primera disponible
        rel_principal = next((r for r in relaciones if r.es_principal), relaciones[0] if relaciones else None)
        id_liga_principal = rel_principal.competicion.pk if (rel_principal and rel_principal.competicion) else None

        data.append({
            'trayectoria_id': t.id,
            'jugadora': jug.id_jugadora,
            'equipo': equipo.id_equipo,
            'color': equipo.color,
            'fecha_inicio': t.fecha_inicio,
            'fecha_fin': t.fecha_fin,
            'imagen': construir_url_imagen(t.imagen),
            'equipo_actual': t.equipo_actual,
            'escudo': construir_url_imagen(escudo),
            'liga': id_liga_principal,  # 👈 ID de la competición principal
            'competiciones': [r.competicion.pk for r in relaciones if r.competicion],  # 🟢 Nueva lista con todos los IDs
            'nombre': equipo.nombre,
            'ImagenJugadora': construir_url_imagen(imagen_jugadora),
            'club': equipo.id_equipo,
            'lat': equipo.latitud,
            'long': equipo.longitud,
        })

    return JsonResponse(data, safe=False)

def jugadora_pais(request):
    nombre = request.GET.get('id', '').strip()  # Realmente es el ID

    if not nombre:
        return JsonResponse({"error": "Nombre de jugadora no proporcionado"}, status=400)

    try:
        jugadora = Jugadora.objects.get(id_jugadora=nombre)

        # 2. Buscamos su nacionalidad PRINCIPAL en la tabla intermedia
        # Usamos .filter().first() por seguridad si hubiera más de una
        relacion_pais = JugadoraPais.objects.filter(
            jugadora=jugadora, 
            es_primaria=True
        ).select_related('pais').first()

    except Jugadora.DoesNotExist:
        return JsonResponse({"error": "No se encontró ninguna jugadora con ese nombre"}, status=404)
    
    pais_id = relacion_pais.pais.id_pais if relacion_pais else None

    return JsonResponse({
        "Pais": pais_id,
        "NCompleto": f"{jugadora.Nombre} {jugadora.Apellidos}",
        "TodasNacionalidades": list(JugadoraPais.objects.filter(jugadora=jugadora).values_list('pais_id', flat=True))
    })

def jugadora_aleatoria(request):
    # 1. Obtener parámetros
    nacionalidades = request.GET.getlist("nacionalidades[]")
    equipos = request.GET.getlist("equipos[]")
    ligas = request.GET.getlist("ligas[]")

    try:
        nacionalidades = [int(x) for x in nacionalidades]
        equipos = [int(x) for x in equipos]
        ligas = [int(x) for x in ligas]
    except ValueError:
        return JsonResponse({"error": "Parámetros inválidos"}, status=400)

    jugadoras_finales = {}

    # Optimizamos la consulta base usando prefetch_related
    base_qs = Jugadora.objects.prefetch_related('jugadorapais_set')

    # Función interna optimizada (SIN order_by('?'))
    def cubrir_criterios_optimizada(lista_ids, campo_filtro):
        for valor_id in lista_ids:
            filtro = {f"{campo_filtro}": valor_id}
            if campo_filtro == "jugadorapais__pais":
                filtro["jugadorapais__es_primaria"] = True
            
            # Traemos SOLO los objetos que coinciden
            candidatas = list(base_qs.filter(**filtro).distinct())
            
            # Elegimos hasta 2 al azar usando Python directamente
            seleccionadas = random.sample(candidatas, min(len(candidatas), 2)) if candidatas else []
            
            for j in seleccionadas:
                if j.id_jugadora not in jugadoras_finales:
                    pais_rel = next((p for p in j.jugadorapais_set.all() if p.es_primaria), None)
                    id_pais = pais_rel.pais_id if pais_rel else None

                    jugadoras_finales[j.id_jugadora] = {
                        "id": j.id_jugadora,
                        "nombre": formatear_nombre_corto(j.Nombre, j.Apellidos),
                        "imagen": construir_url_imagen(j.imagen) if j.imagen else None,
                        "pais": id_pais,
                        "Nacimiento": j.Nacimiento.strftime("%Y-%m-%d") if j.Nacimiento else None,
                    }

    # 2. Asegurar cobertura por cada lista de filtros recibida
    if nacionalidades:
        cubrir_criterios_optimizada(nacionalidades, "jugadorapais__pais")
    if equipos:
        cubrir_criterios_optimizada(equipos, "trayectoria__equipo")
    if ligas:
        # 🟢 Adaptado a la relación intermedia equipo_competicion
        cubrir_criterios_optimizada(ligas, "trayectoria__equipo__equipocompeticion__competicion")

    # 3. Rellenar hasta llegar a 20/30
    if len(jugadoras_finales) < 20:
        filtros_q = Q()
        if nacionalidades:
            filtros_q |= Q(jugadorapais__pais__in=nacionalidades, jugadorapais__es_primaria=True)
        if equipos:
            filtros_q |= Q(trayectoria__equipo__in=equipos)
        if ligas:
            # 🟢 Adaptado a la relación intermedia equipo_competicion
            filtros_q |= Q(trayectoria__equipo__equipocompeticion__competicion__in=ligas)

        if filtros_q:
            candidatas_extras = list(base_qs.filter(filtros_q).distinct())

            # Filtramos las que ya tenemos metidas para no duplicar esfuerzo
            candidatas_reales = [j for j in candidatas_extras if j.id_jugadora not in jugadoras_finales]

            # Tomamos hasta 15 al azar usando Python
            extras_seleccionadas = random.sample(candidatas_reales, min(len(candidatas_reales), 15)) if candidatas_reales else []

            for j in extras_seleccionadas:
                pais_rel = next((p for p in j.jugadorapais_set.all() if p.es_primaria), None)
                jugadoras_finales[j.id_jugadora] = {
                    "id": j.id_jugadora,
                    "nombre": formatear_nombre_corto(j.Nombre, j.Apellidos),
                    "imagen": construir_url_imagen(j.imagen) if j.imagen else None,
                    "pais": pais_rel.pais_id if pais_rel else None,
                    "Nacimiento": j.Nacimiento.strftime("%Y-%m-%d") if j.Nacimiento else None,
                }

    # Mezclamos el resultado final
    resultado = list(jugadoras_finales.values())
    random.shuffle(resultado)

    return JsonResponse(resultado[:30], safe=False)

def jugadoras_poll(request):
    """
    Genera un pool cerrado de jugadoras para el Bingo.

    Garantiza al menos 2 jugadoras por cada país, equipo y liga
    seleccionado, siempre que existan suficientes candidatas.

    Los equipos y las ligas se comprueban mediante la trayectoria
    histórica de las jugadoras.
    """

    # ---------------------------------------------------------
    # 1. Obtener y validar parámetros
    # ---------------------------------------------------------

    try:
        nacionalidades = list(dict.fromkeys(
            int(x) for x in request.GET.getlist("nacionalidades[]")
        ))
        equipos = list(dict.fromkeys(
            int(x) for x in request.GET.getlist("equipos[]")
        ))
        ligas = list(dict.fromkeys(
            int(x) for x in request.GET.getlist("ligas[]")
        ))
    except (ValueError, TypeError):
        return JsonResponse(
            {"error": "Parámetros inválidos"},
            status=400
        )

    # La sesión debe distinguir los pools generados con
    # diferentes combinaciones de criterios.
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

    # ---------------------------------------------------------
    # 2. Función auxiliar para obtener IDs sin duplicados
    # ---------------------------------------------------------

    def obtener_ids(filtro):
        return list(
            Jugadora.objects
            .filter(filtro)
            .order_by()
            .values_list("id_jugadora", flat=True)
            .distinct()
        )

    # IDs de todas las candidatas que cumplen al menos un criterio.
    ids_candidatos = set()

    # IDs de las jugadoras que debemos incluir obligatoriamente.
    ids_seleccionados = set()

    # ---------------------------------------------------------
    # 3. Países: mínimo 2 jugadoras por nacionalidad primaria
    # ---------------------------------------------------------

    for pais_id in nacionalidades:
        ids_pais = obtener_ids(
            Q(
                jugadorapais__pais_id=pais_id,
                jugadorapais__es_primaria=True
            )
        )

        ids_candidatos.update(ids_pais)

        seleccion_pais = random.sample(
            ids_pais,
            min(2, len(ids_pais))
        )

        ids_seleccionados.update(seleccion_pais)

    # ---------------------------------------------------------
    # 4. Equipos: mínimo 2 jugadoras por equipo histórico
    # ---------------------------------------------------------

    for equipo_id in equipos:
        ids_equipo = obtener_ids(
            Q(trayectoria__equipo_id=equipo_id)
        )

        ids_candidatos.update(ids_equipo)

        seleccion_equipo = random.sample(
            ids_equipo,
            min(2, len(ids_equipo))
        )

        ids_seleccionados.update(seleccion_equipo)

    # ---------------------------------------------------------
    # 5. Ligas: mínimo 2 jugadoras por liga histórica
    # ---------------------------------------------------------

    for liga_id in ligas:
        ids_liga = obtener_ids(
            Q(
                trayectoria__equipo__equipocompeticion__competicion_id=liga_id
            )
        )

        ids_candidatos.update(ids_liga)

        seleccion_liga = random.sample(
            ids_liga,
            min(2, len(ids_liga))
        )

        ids_seleccionados.update(seleccion_liga)

    # ---------------------------------------------------------
    # 6. Si no hay criterios, usar todas las jugadoras
    # ---------------------------------------------------------

    if not (nacionalidades or equipos or ligas):
        ids_candidatos = set(
            Jugadora.objects
            .order_by()
            .values_list("id_jugadora", flat=True)
        )

    # ---------------------------------------------------------
    # 6b. Garantizar cobertura de edad: <20 años y 25 años
    # ---------------------------------------------------------

    hoy = date.today()

    filtros_edad = [
        # Menor de 20: nació después de hace 20 años
        Q(Nacimiento__gt=restar_anios(hoy, 20)),
        # 25 años cumplidos: entre hace 26 años (excluido) y hace 25 (incluido)
        Q(
            Nacimiento__gt=restar_anios(hoy, 26),
            Nacimiento__lte=restar_anios(hoy, 25),
        ),
    ]

    for filtro_edad in filtros_edad:
        ids_edad = set(obtener_ids(filtro_edad))

        # Si ya hay una seleccionada que cumple, no hace falta añadir otra
        if ids_seleccionados & ids_edad:
            continue

        # Preferimos una que ya encaje con los criterios elegidos;
        # si no existe, cualquiera de la base de datos
        preferidas = list(ids_edad & ids_candidatos) or list(ids_edad)
        if preferidas:
            ids_seleccionados.add(random.choice(preferidas))

    # ---------------------------------------------------------
    # 7. Completar el pool hasta 30
    # ---------------------------------------------------------

    ids_restantes = list(
        ids_candidatos - ids_seleccionados
    )
    random.shuffle(ids_restantes)

    plazas_restantes = max(0, 30 - len(ids_seleccionados))

    ids_pool = list(ids_seleccionados)
    ids_pool.extend(ids_restantes[:plazas_restantes])

    # Si la cobertura obligatoria supera 30 por el número de
    # criterios, se conservan todas las jugadoras seleccionadas.
    random.shuffle(ids_pool)

    # ---------------------------------------------------------
    # 8. Obtener jugadoras y sus nacionalidades
    # ---------------------------------------------------------

    jugadoras = (
        Jugadora.objects
        .filter(id_jugadora__in=ids_pool)
        .prefetch_related("jugadorapais_set")
    )

    jugadoras_por_id = {
        j.id_jugadora: j
        for j in jugadoras
    }

    resultado = []

    # Conservamos el orden aleatorio del pool.
    for jugadora_id in ids_pool:
        j = jugadoras_por_id.get(jugadora_id)

        if not j:
            continue

        pais_rel = next(
            (
                p for p in j.jugadorapais_set.all()
                if p.es_primaria
            ),
            None
        )

        resultado.append({
            "id": j.id_jugadora,
            "nombre": formatear_nombre_corto(
                j.Nombre,
                j.Apellidos
            ),
            "imagen": (
                construir_url_imagen(j.imagen)
                if j.imagen else None
            ),
            "pais": pais_rel.pais_id if pais_rel else None,
            "Nacimiento": (
                j.Nacimiento.strftime("%Y-%m-%d")
                if j.Nacimiento else None
            ),
        })

    # ---------------------------------------------------------
    # 9. Guardar el pool cerrado en sesión
    # ---------------------------------------------------------

    request.session["bingo_jugadoras_pool"] = resultado
    request.session["bingo_jugadoras_pool_parametros"] = parametros
    request.session.modified = True

    return JsonResponse(resultado, safe=False)

def jugadoras_por_equipo_y_temporada(request):
    equipo_id = request.GET.get("equipo")
    temporada = request.GET.get("temporada")

    if not equipo_id:
        return JsonResponse({"success": [], "error": "Falta el equipo"}, status=400)

    query_filtro = ""
    params = [equipo_id]

    if temporada:
        if temporada == 'actual':
            query_filtro = " AND tc.equipo_actual = 1 "
        else:
            try:
                temporada_int = int(temporada)
                query_filtro = """
                    AND tc.fecha_inicio <= %s 
                    AND (tc.fecha_fin >= %s OR tc.equipo_actual = 1)
                """
                params.extend([f"{temporada_int}-12-31", f"{temporada_int}-01-01"])
            except ValueError:
                return JsonResponse({"success": [], "error": "Temporada inválida"}, status=400)

    with connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT 
                j.id_jugadora,          -- 0
                j.Nombre,               -- 1
                j.Apellidos,            -- 2
                j.Apodo,                -- 3
                j.Nacimiento,           -- 4
                j.imagen,               -- 5
                j.retiro,               -- 6
                j.market_value,         -- 7
                j.altura,               -- 8 (👈 NUEVO: Campo de altura)
                
                -- Trayectoria de la etapa COMPARADA (tc)
                tc.fecha_inicio,        -- 9
                tc.fecha_fin,           -- 10
                tc.equipo_actual,       -- 11

                -- Datos del equipo ACTUAL (tca / e_act)
                e_act.id_equipo,        -- 12
                e_act.nombre,           -- 13
                e_act.escudo,           -- 14
                e_act.color,            -- 15
                ec.id_competicion,      -- 16 (ID de la liga principal)
                l.logo AS liga_logo,    -- 17 (Logo de la tabla ligas)

                -- Nacionalidades
                GROUP_CONCAT(DISTINCT jp.pais ORDER BY jp.es_primaria DESC) AS ids_paises, -- 18
                GROUP_CONCAT(DISTINCT p.iso ORDER BY jp.es_primaria DESC) AS isos_paises,  -- 19

                -- Posiciones
                GROUP_CONCAT(DISTINCT pos.idPosicion ORDER BY jpos.es_primaria DESC) AS ids_posiciones, -- 20
                GROUP_CONCAT(DISTINCT pos.abreviatura ORDER BY jpos.es_primaria DESC) AS abrev_posiciones, -- 21
                GROUP_CONCAT(DISTINCT pos.nombre ORDER BY jpos.es_primaria DESC) AS nombres_posiciones -- 22

            FROM trayectoria tc 
            JOIN jugadoras j ON j.id_jugadora = tc.jugadora
            
            -- LEFT JOIN para equipo actual
            LEFT JOIN trayectoria tca ON tca.jugadora = j.id_jugadora AND tca.equipo_actual = 1
            LEFT JOIN equipos e_act ON tca.equipo = e_act.id_equipo
            
            -- Obtener la competición/liga principal del equipo actual desde equipo_competicion
            LEFT JOIN (
                SELECT id_equipo, MIN(id_competicion) AS id_competicion
                FROM equipo_competicion
                WHERE es_principal = 1
                GROUP BY id_equipo
            ) ec ON ec.id_equipo = e_act.id_equipo
            
            -- JOIN a la tabla 'ligas' relacionando id_liga con id_competicion
            LEFT JOIN ligas l ON l.id_liga = ec.id_competicion

            LEFT JOIN `jugadora-pais` jp ON jp.jugadora = j.id_jugadora
            LEFT JOIN `paises` p ON jp.pais = p.id_pais

            LEFT JOIN `jugadora-posicion` jpos ON jpos.jugadora = j.id_jugadora
            LEFT JOIN `posiciones` pos ON jpos.posicion = pos.idPosicion

            WHERE tc.equipo = %s
            {query_filtro}

            GROUP BY j.id_jugadora, tc.fecha_inicio
            ORDER BY j.market_value DESC
        """, params)

        filas = cursor.fetchall()

    resultado = []
    for fila in filas:
        # Procesamiento de listas (Nacionalidades y Posiciones) usando los nuevos índices tras añadir altura
        lista_ids_paises = [int(x) for x in fila[18].split(',')] if fila[18] else []
        lista_isos_paises = [x.lower() for x in fila[19].split(',')] if fila[19] else []
        lista_ids_posiciones = [int(x) for x in fila[20].split(',')] if fila[20] else []
        lista_abrev_posiciones = fila[21].split(',') if fila[21] else []
        
        # Lógica para Equipo y Liga (Si no hay equipo actual, es retirada)
        es_retirada = fila[12] is None
        escudo_path = fila[14] if fila[14] else 'static/img/equipo-predeterm.svg'
        
        equipo_obj = {
            "id": fila[12],
            "nombre": "Retirada" if es_retirada else fila[13],
            "escudo": "static/img/retirada.svg" if es_retirada else construir_url_imagen(escudo_path),
            "color": fila[15] if fila[15] else "#808080",
            "liga_id": fila[16],
            "liga_logo": "static/img/retirada.svg" if es_retirada else construir_url_imagen(fila[17]),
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
            "altura": fila[8],  # 👈 NUEVO: Se incluye en el objeto devuelto al cliente
            "equipo": equipo_obj,
            "PosicionesIds": lista_ids_posiciones,
            "TodasNacionalidades": lista_ids_paises,
            "pais_iso": lista_isos_paises,
            "trayectoria": {
                "inicio": str(fila[9]) if fila[9] else None,
                "fin": str(fila[10]) if (fila[10] and fila[11] == 0) else "act",
                "actual": bool(fila[11])
            },
            "nacionalidades_ids": lista_ids_paises,
            "nacionalidades_isos": lista_isos_paises,
            "posiciones_ids": lista_ids_posiciones,
            "posiciones_abrev": lista_abrev_posiciones,
            "posicion": lista_abrev_posiciones[0] if lista_abrev_posiciones else "N/A"
        })

    return JsonResponse({"success": resultado})

@csrf_exempt
def actualizar_soccerdonna_url(request):
    """
    Actualiza el campo soccerdonna_url buscando la jugadora en la base
    usando nombre + apellidos, ignorando números iniciales y segundos nombres.
    """
    if request.method != "POST":
        return JsonResponse({"error": "Método no permitido"}, status=405)

    try:
        data = json.loads(request.body)
        name = data.get("name")  # ej: "1 Andrea Tarazona"
        url = data.get("url")

        if not name or not url:
            return JsonResponse({"error": "Faltan name o url"}, status=400)

        # Eliminar números y caracteres no alfabéticos del inicio
        import re
        cleaned_name = re.sub(r"^\d+\s*", "", name).strip()  # "Andrea Tarazona"

        # Separar en palabras
        name_parts = cleaned_name.split()  # ["Andrea", "Tarazona"]

        # Buscar coincidencia parcial de todas las palabras en nombre o apellidos
        # Generamos un queryset que filtre cualquier jugadora que contenga todas las palabras
        queryset = Jugadora.objects.all()
        for part in name_parts:
            queryset = queryset.filter(
                Nombre__icontains=part
            ) | queryset.filter(
                Apellidos__icontains=part
            )

        jugadora = queryset.first()
        if not jugadora:
            return JsonResponse({"error": f"No se encontró jugadora con nombre {cleaned_name}"}, status=404)

        # Actualizar campo
        jugadora.soccerdonna_url = url
        jugadora.save()

        return JsonResponse({
            "status": "ok",
            "jugadora": f"{jugadora.Nombre} {jugadora.Apellidos}",
            "url": url
        })

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

def api_random_player(request):
    # Solo jugadoras con market_value existente
    jugadoras = Jugadora.objects.filter(market_value__isnull=False)

    if not jugadoras.exists():
        return JsonResponse({"error": "No hay jugadoras con market value"}, status=404)

    jugadora = random.choice(jugadoras)

    return JsonResponse({
        "id": jugadora.id_jugadora,
        "nombre": formatear_nombre_corto(jugadora.Nombre, jugadora.Apellidos),
        "market_value": jugadora.market_value,
        "imagen": construir_url_imagen(jugadora.imagen) if jugadora.imagen else None
    })

def reporte_valores_mercado(view_request):
    actualizado = False
    resumen_update = None
    
    if view_request.GET.get('update') == 'true':
        resumen_update = actualizar_market_values(delay_segundos=1)
        actualizado = True

    # Obtenemos la lista general de BD convirtiéndola a lista para mutar los objetos en memoria
    jugadoras = list(Jugadora.objects.exclude(market_value__isnull=True).order_by('-market_value'))
    
    # Inyectamos la URL procesada en cada objeto de jugadora sin tocar el modelo
    for j in jugadoras:
        j.imagen_url = construir_url_imagen(j.imagen)
        j.market_value = formatear_valor_mercado(j.market_value)
        # PRINT DE CONTROL (Revisa la terminal de Django)
        print(f"DEBUG -> RAW DB: '{j.imagen}' (Tipo: {type(j.imagen)}) | GENERADA: '{j.imagen_url}'")
    
    stats = Jugadora.objects.aggregate(
        valor_total=Sum('market_value'),
        valor_medio=Avg('market_value'),
        valor_maximo=Max('market_value'),
    )

    context = {
        'jugadoras': jugadoras,
        'stats': stats,
        'actualizado': actualizado,
        'resumen_update': resumen_update,
    }
    
    return render(view_request, 'futfem/reporte_valores.html', context)
#################################################################################################
########################################EQUIPOS##################################################
#################################################################################################

def equipoxid(request):
    id_equipo = request.GET.get('id')

    if not id_equipo:
        return JsonResponse({"error": "ID de equipo no proporcionado."}, status=400)

    try:
        e = Equipo.objects.get(id_equipo=id_equipo)
        
        # 1. Buscamos la formación principal
        ef = EquipoFormacion.objects.filter(equipo=e).select_related('formacion').order_by('-es_principal').first()
        datos_formacion = None
        if ef and ef.formacion:
            datos_formacion = {
                "id": ef.formacion.id,
                "nombre": ef.formacion.nombre,
                "temporada": ef.temporada
            }

        # 2. Obtenemos todas las relaciones con competiciones
        relaciones = EquipoCompeticion.objects.filter(equipo=e).select_related('competicion', 'competicion__pais')
        
        # 3. Identificamos la competición principal (o la primera si ninguna está marcada como principal)
        rel_principal = relaciones.filter(es_principal=True).first() or relaciones.first()
        
        datos_liga = None
        if rel_principal and rel_principal.competicion:
            comp = rel_principal.competicion
            datos_liga = {
                "id": comp.pk,
                "nombre": comp.nombre,
                "logo": construir_url_imagen(comp.logo) if hasattr(comp, 'logo') and comp.logo else None,
                "pais": comp.pais.nombre if hasattr(comp, 'pais') and comp.pais else None,
                "temporada": rel_principal.temporada
            }

        # 4. Construimos la lista completa con todas sus competiciones
        todas_competiciones = []
        for rel in relaciones:
            comp = rel.competicion
            todas_competiciones.append({
                "id": comp.pk,
                "nombre": comp.nombre,
                "logo": construir_url_imagen(comp.logo) if hasattr(comp, 'logo') and comp.logo else None,
                "pais": comp.pais.nombre if hasattr(comp, 'pais') and comp.pais else None,
                "temporada": rel.temporada,
                "es_principal": rel.es_principal
            })

        # 5. Salida con 'liga' (principal) y 'competiciones' (todas)
        salida = {
            "club": e.id_equipo,
            "nombre": e.nombre,
            "escudo": construir_url_imagen(e.escudo),
            "color": e.color,
            "lat": e.latitud,
            "long": e.longitud,
            "fundacion": e.fundacion,
            "liga": datos_liga,  # 👈 Mantienen la competición principal
            "competiciones": todas_competiciones,  # 🟢 Nueva lista con todas las competiciones
            "formacion": datos_formacion,
        }
        
        return JsonResponse({"success": salida})

    except Equipo.DoesNotExist:
        return JsonResponse({"error": "El equipo no existe."}, status=404)

def equiposxid(request):
    ids = request.GET.getlist('id[]')

    if not ids:
        return JsonResponse({"error": "Faltan parámetros o no se encontraron resultados."}, status=400)

    try:
        ids = [int(i) for i in ids]
    except ValueError:
        return JsonResponse({"error": "IDs inválidos."}, status=400)

    equipos = Equipo.objects.filter(id_equipo__in=ids).prefetch_related('equipocompeticion_set__competicion')

    salida = []
    for e in equipos:
        relaciones = e.equipocompeticion_set.all()
        rel_principal = relaciones.filter(es_principal=True).first() or relaciones.first()
        
        id_liga_principal = rel_principal.competicion.pk if rel_principal and rel_principal.competicion else None

        salida.append({
            "club": e.id_equipo,
            "nombre": e.nombre,
            "escudo": construir_url_imagen(e.escudo),
            "color": e.color,
            "liga": id_liga_principal,
            "competiciones": [r.competicion.pk for r in relaciones if r.competicion]
        })

    return JsonResponse({"success": salida})

def equiposAll(request):
    # Consulta SQL ajustada con LEFT JOIN para obtener el id de la liga principal
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT e.id_equipo AS id, e.nombre, e.escudo, e.color, e.latitud, e.longitud, ec.id_competicion AS liga
            FROM equipos e
            LEFT JOIN equipo_competicion ec ON e.id_equipo = ec.id_equipo AND ec.es_principal = 1
            ORDER BY e.nombre
        """)
        filas = cursor.fetchall()

    equipos = []
    for id_equipo, nombre, escudo, color, latitud, longitud, liga in filas:
        equipos.append({
            "nombre": nombre,
            "id": id_equipo,
            "escudo": construir_url_imagen(escudo),
            "color": color,
            "lat": latitud,
            "long": longitud,
            "liga": liga
        })
    
    return JsonResponse({"success": equipos})

def equiposxliga(request):
    id_liga = request.GET.get('liga')

    if not id_liga:
        return JsonResponse({"error": "Faltan parámetros o no se encontraron resultados."}, status=400)

    try:
        id_liga = int(id_liga)
    except ValueError:
        return JsonResponse({"error": "ID de liga inválido."}, status=400)

    # Consulta adaptada a la tabla intermedia equipo_competicion
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT e.id_equipo, e.nombre, e.escudo, e.color, e.latitud, e.longitud
            FROM equipos e
            JOIN equipo_competicion ec ON e.id_equipo = ec.id_equipo
            WHERE ec.id_competicion = %s
            ORDER BY e.nombre
        """, [id_liga])
        filas = cursor.fetchall()

    equipos = []
    for id_equipo, nombre, escudo, color, latitud, longitud in filas:
        equipos.append({
            "nombre": nombre,
            "id": id_equipo,
            "escudo": construir_url_imagen(escudo),
            "color": color,
            "lat": latitud,
            "lon": longitud
        })

    return JsonResponse({"success": equipos})

def equipoxnombre(request):
    nombre = request.GET.get('nombre', '').strip()

    if not nombre:
        return JsonResponse({"error": "Falta el nombre del equipo"}, status=400)

    equipos = Equipo.objects.filter(nombre__icontains=nombre).prefetch_related('equipocompeticion_set__competicion')

    salida = []
    for e in equipos:
        relaciones = e.equipocompeticion_set.all()
        rel_principal = relaciones.filter(es_principal=True).first() or relaciones.first()
        id_liga_principal = rel_principal.competicion.pk if rel_principal and rel_principal.competicion else None

        salida.append({
            "id_equipo": e.id_equipo,
            "liga": id_liga_principal,
            "nombre": e.nombre,
            "escudo": construir_url_imagen(e.escudo),
            "color": e.color,
            "competiciones": [r.competicion.pk for r in relaciones if r.competicion]
        })

    return JsonResponse(salida, safe=False)

def equipo_to_dict(equipo):
    if not equipo:
        return None

    relaciones = equipo.equipocompeticion_set.select_related('competicion').all()
    rel_principal = relaciones.filter(es_principal=True).first() or relaciones.first()

    datos_liga_principal = None
    if rel_principal and rel_principal.competicion:
        comp = rel_principal.competicion
        datos_liga_principal = {
            "id": comp.pk,
            "nombre": comp.nombre,
            "logo": construir_url_imagen(comp.logo)
        }

    todas_competiciones = []
    for rel in relaciones:
        if rel.competicion:
            todas_competiciones.append({
                "id": rel.competicion.pk,
                "nombre": rel.competicion.nombre,
                "logo": construir_url_imagen(rel.competicion.logo),
                "temporada": rel.temporada,
                "es_principal": rel.es_principal
            })

    return {
        "id": equipo.id_equipo,
        "nombre": equipo.nombre,
        "escudo": construir_url_imagen(equipo.escudo),
        "color": equipo.color,
        "liga": datos_liga_principal,        # Liga/Competición principal
        "competiciones": todas_competiciones  # Lista completa de competiciones
    }

#################################################################################################
#########################################PAISES##################################################
#################################################################################################

def paisesxid(request):
    ids = request.GET.getlist('id[]')  # Recupera id[]=1&id[]=2&id[]=3

    if not ids:
        return JsonResponse({"error": "Faltan parámetros o no se encontraron resultados."}, status=400)

    # Convertir a enteros
    try:
        ids = [int(i) for i in ids]
    except ValueError:
        return JsonResponse({"error": "IDs inválidos."}, status=400)

    # Consulta
    paises = Pais.objects.filter(id_pais__in=ids)

    salida = []
    for p in paises:
        salida.append({
            "pais": p.id_pais,
            "nombre": p.nombre,
            "iso": p.iso
        })

    return JsonResponse({"success": salida})

def paisesall(request):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id_pais AS id, nombre, bandera 
            FROM paises 
            ORDER BY nombre
        """)
        filas = cursor.fetchall()

    paises = []
    for id_pais, nombre, iso in filas:
        paises.append({
            "nombre": nombre,
            "id": id_pais,
            "iso": iso
        })
    
    return JsonResponse({"success": paises})

def paisxnombre(request):
    nombre_query = request.GET.get('nombre', '').strip().lower()

    if not nombre_query:
        return JsonResponse({"error": "Falta el nombre"}, status=400)

    # 1. Intento rápido: Buscar en tu DB (Español o ISO)
    paises_db = Pais.objects.filter(
        Q(nombre__icontains=nombre_query) | 
        Q(iso__iexact=nombre_query)
    ).distinct()[:10]

    # 2. Si no hay resultados o quieres ampliar, buscamos por otros idiomas usando pycountry
    ids_encontrados = [p.id_pais for p in paises_db]
    
    # Buscamos el código ISO en la librería internacional
    try:
        # Esto busca en todos los nombres oficiales (inglés, francés, etc.) que pycountry conoce
        search_results = pycountry.countries.search_fuzzy(nombre_query)
        for country in search_results:
            # Buscamos en nuestra DB el país que coincida con el ISO encontrado
            p_extra = Pais.objects.filter(iso__iexact=country.alpha_2).first()
            if p_extra and p_extra.id_pais not in ids_encontrados:
                # Lo añadimos a la lista de objetos de Django
                paises_db = list(paises_db) + [p_extra]
                ids_encontrados.append(p_extra.id_pais)
    except LookupError:
        pass # No se encontraron coincidencias internacionales

    # 3. Formatear la salida
    salida = []
    for p in paises_db[:10]: # Limitamos a los 10 mejores
        salida.append({
            "pais": p.id_pais,
            "nombre": p.nombre, # Siempre devolvemos tu nombre en español
            "iso": p.iso.lower()
        })

    return JsonResponse(salida, safe=False)

def obtener_paises_con_ligas(request):
    # .values_list('pais', flat=True) obtiene solo las IDs de los países en la tabla ligas
    # .distinct() elimina duplicados a nivel de base de datos (SELECT DISTINCT)
    ids_paises = Competicion.objects.values_list('pais', flat=True).distinct()
    
    # Si necesitas los objetos completos de Pais:
    # Filtramos la tabla Pais usando la lista de IDs que acabamos de obtener
    paises = Pais.objects.filter(id_pais__in=ids_paises).values('id_pais', 'nombre', 'iso')
    
    return JsonResponse(list(paises), safe=False)

def pais_to_dict(pais):
    if not pais:
        return None
    return {
        "id": pais.id_pais, # Ajusta según la PK de tu modelo Pais (ej: pais.id)
        "nombre": pais.nombre,
        "iso": pais.iso.lower() if pais.iso else None,
        # Añade aquí otros campos de Pais si los necesitas
    }
#################################################################################################
#########################################LIGAS###################################################
#################################################################################################

def ligasxid(request):
    ids = request.GET.getlist('id[]')  # Recupera id[]=1&id[]=2&id[]=3

    if not ids:
        return JsonResponse({"error": "Faltan parámetros o no se encontraron resultados."}, status=400)

    # Convertir a enteros
    try:
        ids = [int(i) for i in ids]
    except ValueError:
        return JsonResponse({"error": "IDs inválidos."}, status=400)

    # Consulta
    ligas = Competicion.objects.filter(id_liga__in=ids)

    salida = []
    for l in ligas:
        escudo_base64 = None
        if l.logo: 
            try:
                escudo_base64 = l.logo
            except Exception:
                escudo_base64 = None

        salida.append({
            "liga": l.id_liga,
            "nombre": l.nombre,
            "logo": construir_url_imagen(escudo_base64)
        })

    return JsonResponse({"success": salida})

def ligasxpais(request):
    pais_id = request.GET.get('pais')

    if not pais_id:
        return JsonResponse(
            {"error": "Falta el parámetro 'pais'."},
            status=400
        )

    try:
        pais_id = int(pais_id)
    except ValueError:
        return JsonResponse(
            {"error": "ID de país inválido."},
            status=400
        )


    # Consulta
    ligas = Competicion.objects.filter(pais=pais_id)

    salida = []
    for l in ligas:

        salida.append({
            "liga": l.id_liga,
            "nombre": l.nombre,
            "logo": construir_url_imagen(l.logo),
            "tipo": l.tipo_id
        })

    return JsonResponse({"success": salida})
#################################################################################################
#######################################POSICIONES################################################
#################################################################################################

def posicionesall(request): 
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT idPosicion AS id, nombre, abreviatura, idPosicionPadre 
            FROM posiciones 
            ORDER BY nombre
        """)
        filas = cursor.fetchall()

    posiciones = []
    for idPosicion, nombre, abreviatura, idPosicionPadre in filas:
        posiciones.append({
            "nombre": nombre,
            "id": idPosicion,
            "abreviatura": abreviatura,
            "idPosicionPadre": idPosicionPadre
        })
    
    return JsonResponse({"success": posiciones})

def posicion_por_jugadora(request):
    jugadora_id = request.GET.get("id")

    if not jugadora_id:
        return JsonResponse({"error": "ID de jugadora no proporcionado"}, status=400)

    try:
        jugadora_id = int(jugadora_id)
    except ValueError:
        return JsonResponse({"error": "ID inválido"}, status=400)

    query = """
        SELECT posiciones.idPosicion, posiciones.nombre, posiciones.abreviatura, posiciones.idPosicionPadre
        FROM posiciones
        LEFT JOIN jugadora_posicion j
            ON posiciones.idPosicion = j.posicion
        WHERE j.jugadora = %s;
    """

    with connection.cursor() as cursor:
        cursor.execute(query, [jugadora_id])
        filas = cursor.fetchall()

    if not filas:
        return JsonResponse({"error": "No se encontró ninguna jugadora con ese ID"}, safe=False)

    resultado = [{"Posicion": fila[0]} for fila in filas]

    return JsonResponse({"success": resultado})

def posicionxnombre(request):
    query_input = request.GET.get('nombre', '').strip()
    if not query_input:
        return JsonResponse({'error': 'Falta nombre'}, status=400)

    # 1. Normalizamos espacios
    query_input = re.sub(' +', ' ', query_input)
    # 2. Dividimos por palabras: "Emma H" -> ["Emma", "H"]
    palabras = query_input.split(' ')

    # 3. Creamos el campo anotado
    queryset = Posicion.objects.annotate(
        nombre_completo=Concat('nombre', Value(' '), 'abreviatura', output_field=CharField())
    )

    # 4. Filtramos: CADA palabra debe estar en el nombre_completo
    # Esto permite buscar "H Emma" o "Emma Holmgren" o "Emma H"
    for palabra in palabras:
        queryset = queryset.filter(
            Q(nombre__icontains=palabra) | Q(abreviatura__icontains=palabra)
        )

    # 5. Limitamos resultados para que el autocompletado sea rápido
    posiciones = queryset.only('idPosicion')[:10]

    if not posiciones.exists():
        return JsonResponse([], safe=False) # Mandar lista vacía es mejor que un 404 para el JS

    data = [{
        'id_posicion': j.idPosicion,
        'abreviatura': j.abreviatura,
        'nombre': j.nombre,
    } for j in posiciones]

    return JsonResponse(data, safe=False)

def posicion_to_dict(posicion):
    if not posicion:
        return None

    return {
        "id": posicion.idPosicion,
        "nombre": posicion.nombre,
        "abreviatura": posicion.abreviatura,
        "PosicionPadre": {
            "id": posicion_to_dict(posicion.idPosicionPadre),
        } if posicion.idPosicionPadre else None
    }
#################################################################################################
#########################################TROFEOS#################################################
#################################################################################################

def trofeos_individuales(request):
    jugadora = request.GET.get("jugadora")

    if not jugadora:
        return JsonResponse({"error": "ID de jugadora no proporcionado"}, status=400)
    try:
        jugadora = int(jugadora)
    except ValueError:
        return JsonResponse({"error": "ID inválido"}, status=400)
    query = """
        SELECT t.id, t.nombre, t.tipo, t.icono
        FROM trofeos t
        INNER JOIN `jugadora-trofeo` ti ON t.id = ti.trofeo WHERE ti.jugadora = %s;
    """
    with connection.cursor() as cursor:
        cursor.execute(query, [jugadora])
        filas = cursor.fetchall()
    if not filas:
        return JsonResponse({"error": "No se encontraron trofeos para esa jugadora"}, safe=False)
    resultado = []
    for fila in filas:
        resultado.append({
            "id": fila[0],
            "nombre": fila[1],
            "tipo": fila[2],
            "icono": construir_url_imagen(fila[3]),
        })
    return JsonResponse({"success": resultado})

def equipo_palmares(request):
    equipos_raw = request.GET.get("equipos") or request.GET.get("equipo")
    temporadas_raw = request.GET.get("temporadas", "1950-act")

    if not equipos_raw:
        return JsonResponse({"error": "IDs de equipos no proporcionados"}, status=400)

    try:
        lista_equipos = [int(x.strip()) for x in equipos_raw.split(",") if x.strip()]
        lista_temporadas = [x.strip() for x in temporadas_raw.split(",") if x.strip()]
    except ValueError:
        return JsonResponse({"error": "Datos inválidos en la petición"}, status=400)

    if len(lista_temporadas) == 1 and len(lista_equipos) > 1:
        lista_temporadas = lista_temporadas * len(lista_equipos)

    # 1. ORM optimizado
    registros_trofeos = (
        EquipoTrofeo.objects.filter(equipo_id__in=lista_equipos)
        .select_related(
            'trofeo', 
            'trofeo__competicion', 
            'trofeo__competicion__tipo', 
            'trofeo__competicion__pais'
        )
    )

    if not registros_trofeos.exists():
        return JsonResponse({"success": [[] for _ in lista_equipos]})

    # 2. Procesamos el palmarés
    resultado_final = []

    for idx, id_buscado in enumerate(lista_equipos):
        try:
            temp_filtro = lista_temporadas[idx] if idx < len(lista_temporadas) else "1950-act"
            filtro_inicio, filtro_fin = parse_temporada(temp_filtro)
        except (ValueError, IndexError):
            filtro_inicio, filtro_fin = 1950, 2099

        resultado_etapa = []

        for eq_trofeo in registros_trofeos:
            if eq_trofeo.equipo_id == id_buscado:
                try:
                    trofeo_inicio, trofeo_fin = parse_temporada(eq_trofeo.temporada)
                except ValueError:
                    continue

                if trofeo_inicio < filtro_fin and trofeo_fin > filtro_inicio:
                    trofeo = eq_trofeo.trofeo
                    competicion = trofeo.competicion if trofeo else None

                    # Objeto País completo
                    datos_pais = None
                    if competicion and competicion.pais:
                        datos_pais = {
                            "id": getattr(competicion.pais, 'id_pais', getattr(competicion.pais, 'pk', None)),
                            "nombre": competicion.pais.nombre,
                            "iso": competicion.pais.iso.lower() if getattr(competicion.pais, 'iso', None) else None
                        }

                    # Objeto Tipo de Competición completo
                    datos_tipo = None
                    if competicion and competicion.tipo:
                        datos_tipo = {
                            "id": getattr(competicion.tipo, 'id', getattr(competicion.tipo, 'pk', None)),
                            "nombre": competicion.tipo.nombre
                        }

                    # Objeto Competición Completo
                    datos_competicion = None
                    if competicion:
                        datos_competicion = {
                            "id": getattr(competicion, 'id_liga', competicion.pk),
                            "nombre": competicion.nombre,
                            "slug": getattr(competicion, 'slug', None),
                            "logo": construir_url_imagen(getattr(competicion, 'logo', getattr(competicion, 'imagen', None))),
                            "tipo": datos_tipo,
                            "pais": datos_pais
                        }

                    resultado_etapa.append({
                        "id": trofeo.id,
                        "nombre": trofeo.nombre,
                        "icono": construir_url_imagen(trofeo.icono),
                        "temporada": eq_trofeo.temporada,
                        "competicion": datos_competicion  # 👈 Objeto competición completo
                    })

        resultado_final.append(resultado_etapa)

    return JsonResponse({"success": resultado_final})

def trofeosxid (request):
    ids = request.GET.getlist('id[]')  # Recupera id[]=1&id[]=2&id[]=3

    if not ids:
        return JsonResponse({"error": "Faltan parámetros o no se encontraron resultados."}, status=400)

    # Convertir a enteros
    try:
        ids = [int(i) for i in ids]
    except ValueError:
        return JsonResponse({"error": "IDs inválidos."}, status=400)

    # Consulta
    trofeos = Trofeo.objects.filter(id__in=ids)

    salida = []
    for t in trofeos:

        salida.append({
            "id": t.id,
            "nombre": t.nombre,
            "tipo": t.tipo,
            "icono": construir_url_imagen(t.icono)
        })

    return JsonResponse({"success": salida})
