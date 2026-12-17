from django.http import JsonResponse
from django.views.decorators.http import require_GET
from futfem.models import Equipo, EquipoFormacion
from futfem.utils import construir_url_imagen


def _competicion_item_dict(rel):
    comp = rel.competicion
    if not comp:
        return None
    logo = getattr(comp, "logo", None)
    pais = getattr(comp, "pais", None)
    return {
        "id": comp.pk,
        "nombre": comp.nombre,
        "logo": construir_url_imagen(logo) if logo else None,
        "pais": pais.nombre if pais else None,
        "temporada": rel.temporada,
        "es_principal": rel.es_principal,
    }


def _obtener_liga_principal(relaciones):
    for rel in relaciones:
        if rel.es_principal and rel.competicion:
            return rel
    for rel in relaciones:
        if rel.competicion:
            return rel
    return None


def equipo_to_dict(equipo):
    if not equipo:
        return None

    relaciones = list(equipo.equipocompeticion_set.all())
    rel_principal = _obtener_liga_principal(relaciones)

    datos_liga_principal = None
    if rel_principal and rel_principal.competicion:
        comp = rel_principal.competicion
        logo = getattr(comp, "logo", None)
        datos_liga_principal = {
            "id": comp.pk,
            "nombre": comp.nombre,
            "logo": construir_url_imagen(logo) if logo else None,
        }

    todas_competiciones = []
    for rel in relaciones:
        item = _competicion_item_dict(rel)
        if item:
            todas_competiciones.append(item)

    return {
        "id": equipo.id_equipo,
        "nombre": equipo.nombre,
        "escudo": construir_url_imagen(equipo.escudo),
        "color": equipo.color,
        "liga": datos_liga_principal,
        "competiciones": todas_competiciones,
    }


@require_GET
def equipoxid(request):
    id_equipo_raw = request.GET.get("id")
    if not id_equipo_raw:
        return JsonResponse({"error": "ID de equipo no proporcionado."}, status=400)

    try:
        id_equipo = int(id_equipo_raw)
    except ValueError:
        return JsonResponse({"error": "ID de equipo inválido."}, status=400)

    try:
        equipo = (
            Equipo.objects.prefetch_related("equipocompeticion_set__competicion__pais")
            .get(id_equipo=id_equipo)
        )
    except Equipo.DoesNotExist:
        return JsonResponse({"error": "El equipo no existe."}, status=404)

    ef = (
        EquipoFormacion.objects.filter(equipo=equipo)
        .select_related("formacion")
        .order_by("-es_principal")
        .first()
    )
    datos_formacion = None
    if ef and ef.formacion:
        datos_formacion = {
            "id": ef.formacion.id,
            "nombre": ef.formacion.nombre,
            "temporada": ef.temporada,
        }

    relaciones = list(equipo.equipocompeticion_set.all())
    rel_principal = _obtener_liga_principal(relaciones)

    datos_liga = None
    if rel_principal:
        comp = rel_principal.competicion
        logo = getattr(comp, "logo", None)
        pais = getattr(comp, "pais", None)
        datos_liga = {
            "id": comp.pk,
            "nombre": comp.nombre,
            "logo": construir_url_imagen(logo) if logo else None,
            "pais": pais.nombre if pais else None,
            "temporada": rel_principal.temporada,
        }

    todas_competiciones = [
        item for rel in relaciones if (item := _competicion_item_dict(rel)) is not None
    ]

    salida = {
        "club": equipo.id_equipo,
        "nombre": equipo.nombre,
        "escudo": construir_url_imagen(equipo.escudo),
        "color": equipo.color,
        "lat": equipo.latitud,
        "long": equipo.longitud,
        "fundacion": equipo.fundacion,
        "liga": datos_liga,
        "competiciones": todas_competiciones,
        "formacion": datos_formacion,
    }
    return JsonResponse({"success": salida})


@require_GET
def equiposxid(request):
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

    equipos = Equipo.objects.filter(id_equipo__in=ids).prefetch_related(
        "equipocompeticion_set__competicion"
    )

    salida = []
    for e in equipos:
        relaciones = list(e.equipocompeticion_set.all())
        rel_principal = _obtener_liga_principal(relaciones)
        id_liga_principal = (
            rel_principal.competicion.pk
            if rel_principal and rel_principal.competicion
            else None
        )
        salida.append({
            "club": e.id_equipo,
            "nombre": e.nombre,
            "escudo": construir_url_imagen(e.escudo),
            "color": e.color,
            "liga": id_liga_principal,
            "competiciones": [
                r.competicion.pk for r in relaciones if r.competicion
            ],
        })

    return JsonResponse({"success": salida})


@require_GET
def equiposAll(request):
    equipos = Equipo.objects.prefetch_related(
        "equipocompeticion_set__competicion"
    ).order_by("nombre")

    salida = []
    for e in equipos:
        rel_principal = _obtener_liga_principal(list(e.equipocompeticion_set.all()))
        salida.append({
            "nombre": e.nombre,
            "id": e.id_equipo,
            "escudo": construir_url_imagen(e.escudo),
            "color": e.color,
            "lat": e.latitud,
            "long": e.longitud,
            "liga": rel_principal.competicion.pk if rel_principal else None,
        })

    return JsonResponse({"success": salida})


@require_GET
def equiposxliga(request):
    id_liga_raw = request.GET.get("liga")
    if not id_liga_raw:
        return JsonResponse(
            {"error": "Faltan parámetros o no se encontraron resultados."},
            status=400,
        )

    try:
        id_liga = int(id_liga_raw)
    except ValueError:
        return JsonResponse({"error": "ID de liga inválido."}, status=400)

    equipos = (
        Equipo.objects.filter(equipocompeticion__competicion_id=id_liga)
        .distinct()
        .order_by("nombre")
    )

    salida = [
        {
            "nombre": e.nombre,
            "id": e.id_equipo,
            "escudo": construir_url_imagen(e.escudo),
            "color": e.color,
            "lat": e.latitud,
            "lon": e.longitud,
        }
        for e in equipos
    ]

    return JsonResponse({"success": salida})


@require_GET
def equipoxnombre(request):
    nombre = (request.GET.get("nombre") or "").strip()
    if not nombre:
        return JsonResponse({"error": "Falta el nombre del equipo"}, status=400)

    equipos = Equipo.objects.filter(nombre__icontains=nombre).prefetch_related(
        "equipocompeticion_set__competicion"
    )

    salida = []
    for e in equipos:
        relaciones = list(e.equipocompeticion_set.all())
        rel_principal = _obtener_liga_principal(relaciones)
        id_liga_principal = (
            rel_principal.competicion.pk
            if rel_principal and rel_principal.competicion
            else None
        )
        salida.append({
            "id_equipo": e.id_equipo,
            "liga": id_liga_principal,
            "nombre": e.nombre,
            "escudo": construir_url_imagen(e.escudo),
            "color": e.color,
            "competiciones": [
                r.competicion.pk for r in relaciones if r.competicion
            ],
        })

    return JsonResponse(salida, safe=False)