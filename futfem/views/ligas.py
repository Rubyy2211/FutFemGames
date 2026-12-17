from django.http import JsonResponse
from django.views.decorators.http import require_GET
from futfem.models import Competicion
from futfem.utils import construir_url_imagen


@require_GET
def ligasxid(request):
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

    ligas = Competicion.objects.filter(id_liga__in=ids)
    salida = [
        {
            "liga": liga.id_liga,
            "nombre": liga.nombre,
            "logo": construir_url_imagen(liga.logo),
        }
        for liga in ligas
    ]
    return JsonResponse({"success": salida})


@require_GET
def ligasxpais(request):
    pais_raw = request.GET.get("pais")
    if not pais_raw:
        return JsonResponse(
            {"error": "Falta el parámetro 'pais'."},
            status=400,
        )

    try:
        pais_id = int(pais_raw)
    except ValueError:
        return JsonResponse(
            {"error": "ID de país inválido."},
            status=400,
        )

    ligas = Competicion.objects.filter(pais=pais_id)
    salida = [
        {
            "liga": liga.id_liga,
            "nombre": liga.nombre,
            "logo": construir_url_imagen(liga.logo),
            "tipo": liga.tipo_id,
        }
        for liga in ligas
    ]
    return JsonResponse({"success": salida})