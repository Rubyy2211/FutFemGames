# tu_app/middleware.py
from MySQLdb import DatabaseError
from django.http import JsonResponse
import logging
from whitenoise.middleware import WhiteNoiseMiddleware

logger = logging.getLogger(__name__)

class CustomWhiteNoiseMiddleware(WhiteNoiseMiddleware):
    def process_response(self, request, response):
        # Si la URL contiene /clubes/ y la respuesta es una imagen (200 OK)
        if "/clubes/" in request.path.lower() and response.status_code == 200:
            # Forzamos la cabecera que hace feliz a Lighthouse
            response['Cache-Control'] = 'public, max-age=31536000, immutable'
        return response

    def update_content_types(self):
        super().update_content_types()
        # Aseguramos que reconozca imágenes si hay formatos raros
        self.content_types['.webp'] = 'image/webp'


class DatabaseErrorMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, DatabaseError):
            logger.exception("Error de base de datos en %s", request.path)
            return JsonResponse(
                {"error": "Servicio temporalmente no disponible por error de base de datos."},
                status=503,
            )
        return None