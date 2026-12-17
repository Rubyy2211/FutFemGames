from collections import defaultdict
from django.http import JsonResponse
from django.views.decorators.http import require_GET
from futfem.models import EquipoTrofeo, Trofeo
from futfem.utils import construir_url_imagen, parse_temporada


@require_GET
def trofeos_individuales(request):
    jugadora_raw = request.GET.get("jugadora")
    if not jugadora_raw:
        return JsonResponse(
            {"error": "ID de jugadora no proporcionado"},
            status=400,
        )

    try:
        jugadora_id = int(jugadora_raw)
    except ValueError:
        return JsonResponse({"error": "ID inválido"}, status=400)

    relaciones = (
        JugadoraTrofeo.objects.filter(jugadora_id=jugadora_id)
        .select_related("trofeo")
    )
    resultado = [
        {
            "id": rel.trofeo.id,
            "nombre": rel.trofeo.nombre,
            "tipo": rel.trofeo.tipo,
            "icono": construir_url_imagen(rel.trofeo.icono),
        }
        for rel in relaciones
        if rel.trofeo
    ]

    if not resultado:
        return JsonResponse(
            {"error": "No se encontraron trofeos para esa jugadora"},
            status=404,
        )

    return JsonResponse({"success": resultado})


@require_GET
def equipo_palmares(request):
    equipos_raw = request.GET.get("equipos") or request.GET.get("equipo")
    temporadas_raw = request.GET.get("temporadas", "1950-act")

    if not equipos_raw:
        return JsonResponse(
            {"error": "IDs de equipos no proporcionados"},
            status=400,
        )

    try:
        lista_equipos = [
            int(x.strip()) for x in equipos_raw.split(",") if x.strip()
        ]
        lista_temporadas = [
            x.strip() for x in temporadas_raw.split(",") if x.strip()
        ]
    except ValueError:
        return JsonResponse(
            {"error": "Datos inválidos en la petición"},
            status=400,
        )

    if not lista_equipos:
        return JsonResponse(
            {"error": "IDs de equipos no proporcionados"},
            status=400,
        )

    if len(lista_temporadas) == 1 and len(lista_equipos) > 1:
        lista_temporadas = lista_temporadas * len(lista_equipos)

    registros_trofeos = list(
        EquipoTrofeo.objects.filter(equipo_id__in=lista_equipos).select_related(
            "trofeo",
            "trofeo__competicion",
            "trofeo__competicion__tipo",
            "trofeo__competicion__pais",
        )
    )

    if not registros_trofeos:
        return JsonResponse({"success": [[] for _ in lista_equipos]})

    trofeos_por_equipo = defaultdict(list)
    for eq_trofeo in registros_trofeos:
        trofeos_por_equipo[eq_trofeo.equipo_id].append(eq_trofeo)

    resultado_final = []
    for idx, id_buscado in enumerate(lista_equipos):
        temp_filtro = (
            lista_temporadas[idx]
            if idx < len(lista_temporadas)
            else "1950-act"
        )
        try:
            filtro_inicio, filtro_fin = parse_temporada(temp_filtro)
        except ValueError:
            filtro_inicio, filtro_fin = 1950, 2099

        resultado_etapa = []
        for eq_trofeo in trofeos_por_equipo.get(id_buscado, []):
            try:
                trofeo_inicio, trofeo_fin = parse_temporada(
                    eq_trofeo.temporada
                )
            except ValueError:
                continue

            if trofeo_inicio < filtro_fin and trofeo_fin > filtro_inicio:
                trofeo = eq_trofeo.trofeo
                competicion = trofeo.competicion if trofeo else None

                datos_pais = None
                if competicion and competicion.pais:
                    datos_pais = {
                        "id": getattr(
                            competicion.pais,
                            "id_pais",
                            competicion.pais.pk,
                        ),
                        "nombre": competicion.pais.nombre,
                        "iso": (
                            competicion.pais.iso.lower()
                            if getattr(competicion.pais, "iso", None)
                            else None
                        ),
                    }

                datos_tipo = None
                if competicion and competicion.tipo:
                    datos_tipo = {
                        "id": getattr(
                            competicion.tipo,
                            "id",
                            competicion.tipo.pk,
                        ),
                        "nombre": competicion.tipo.nombre,
                    }

                datos_competicion = None
                if competicion:
                    datos_competicion = {
                        "id": getattr(
                            competicion,
                            "id_liga",
                            competicion.pk,
                        ),
                        "nombre": competicion.nombre,
                        "slug": getattr(competicion, "slug", None),
                        "logo": construir_url_imagen(
                            getattr(
                                competicion,
                                "logo",
                                getattr(competicion, "imagen", None),
                            )
                        ),
                        "tipo": datos_tipo,
                        "pais": datos_pais,
                    }

                resultado_etapa.append({
                    "id": trofeo.id if trofeo else None,
                    "nombre": trofeo.nombre if trofeo else None,
                    "icono": (
                        construir_url_imagen(trofeo.icono)
                        if trofeo
                        else None
                    ),
                    "temporada": eq_trofeo.temporada,
                    "competicion": datos_competicion,
                })

        resultado_final.append(resultado_etapa)

    return JsonResponse({"success": resultado_final})


@require_GET
def trofeosxid(request):
    ids_raw = request.GET.getlist("id[]")
    if not ids_raw:
        return JsonResponse(
            {"error": "Faltan parámetros o no se encontraron resultados."},
            status=400,
        )

    try:
        ids = [int(i) for i in ids_raw]
    except ValueError:
        return JsonResponse({"error": "IDs inválidos."}, status=400)

    trofeos = Trofeo.objects.filter(id__in=ids)
    salida = [
        {
            "id": trofeo.id,
            "nombre": trofeo.nombre,
            "tipo": trofeo.tipo,
            "icono": construir_url_imagen(trofeo.icono),
        }
        for trofeo in trofeos
    ]
    return JsonResponse({"success": salida})