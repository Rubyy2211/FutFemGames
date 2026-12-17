from asyncio.log import logger
import json, logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET
from futfem.models import Jugadora

from futfem.services.soccerdonna_service import (
    get_player_urls_from_club,
    obtener_valor_mercado_desde_url,
    actualizar_market_values
)

def _parse_json_body(request):
    try:
        return json.loads(request.body), None
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, JsonResponse({"error": "Cuerpo JSON inválido"}, status=400)

@require_POST
def actualizar_soccerdonna_url(request):
    """
    Espera un POST con JSON: { name: "Rika González", url: "..." }
    Actualiza la jugadora cuyo nombre coincida parcialmente con name
    """
    data, error_response = _parse_json_body(request)
    if error_response:
        return error_response
    
    if request.method != "POST":
        return JsonResponse({"error": "Método no permitido"}, status=405)

    try:
        name = data.get("name").strip()
        url = data.get("url").strip()

        if not name or not url:
            return JsonResponse({"error": "Faltan name o url"}, status=400)

        # Buscar en la base de datos usando __icontains para coincidencia parcial
        jugadora = Jugadora.objects.filter(nombre__icontains=name).first()
        if not jugadora:
            return JsonResponse({"error": f"No se encontró jugadora con nombre {name}"}, status=404)

        jugadora.soccerdonna_url = url
        jugadora.save(update_fields=["soccerdonna_url"])

        return JsonResponse({"status": "ok", "jugadora": jugadora.nombre, "url": url})

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)

@require_GET
def api_club_players(request):
    club_url = (request.GET.get("club_url") or "").strip()

    if not club_url:
        return JsonResponse({"error": "No se proporcionó club_url"}, status=400)

    try:
        urls = get_player_urls_from_club(club_url)
        return JsonResponse({"player_urls": urls})
    except Exception as e:
        logger.exception("Error al obtener jugadores del club: %s", club_url)
        return JsonResponse({"error": str(e)}, status=500)


@require_POST
def obtener_valor_mercado(request):
    data, error_response = _parse_json_body(request)
    if error_response:
        return error_response
    
    if request.method != "POST":
        return JsonResponse({"error": "Método no permitido"}, status=405)

    url = (data.get("url") or "").strip()
    
    if not url:
        return JsonResponse({"error": "URL no proporcionada"}, status=400)

    try:
        result = obtener_valor_mercado_desde_url(url)
        return JsonResponse(result, safe=isinstance(result, dict))

    except Exception as e:
        logger.exception("Error al obtener valor de mercado desde URL: %s", url)
        return JsonResponse({"error": str(e)}, status=500)

@require_POST
def actualizar_valores_jugadoras(request):
    if request.method != "POST":
        return JsonResponse({"error": "Método no permitido"}, status=405)

    try:
        actualizar_market_values()
        return JsonResponse({"status": "ok"})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=500)