"""
URL configuration for FutFemGames project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.views.decorators.http import require_GET
from django.contrib import admin
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import path, include
from django.conf import settings
from django.views.i18n import JavaScriptCatalog, set_language
from django.views.decorators.csrf import csrf_exempt
from django.views.static import serve
from django.utils.cache import patch_cache_control

admin.site.site_header = "FutFem Games Admin"       # Título de la barra superior
admin.site.site_title = "Panel de Control"          # Título de la pestaña del navegador
admin.site.index_title = "Gestión del Juego"        # Subtítulo en la página de inicio

@require_GET
def healthz(request):
    return HttpResponse("ok", status=200, content_type="text/plain; charset=utf-8")

urlpatterns = [
    #path("__reload__/", include("django_browser_reload.urls")),
    #path("__debug__/", include("debug_toolbar.urls")),
    path("healthz/", healthz, name="healthz"),
    path("healthz", healthz),
    path('admin/', admin.site.urls),
    path('', include('minijuegos.urls')),
    path('api/', include('futfem.urls')),
    path('', include('usuarios.urls')),
    #path('', include('FutFemWiki.urls')),
    path('i18n/setlang/', csrf_exempt(set_language), name='set_language'),
    path('jsi18n/', JavaScriptCatalog.as_view(), name='javascript-catalog'),
]


def serve_media_with_smart_cache(request, path, document_root=None, show_indexes=False):
    response = serve(request, path, document_root, show_indexes)
    # Si es un escudo (carpeta clubes), le damos 1 año de vida
    if "/clubes/" in request.path.lower() and response.status_code == 200:
        patch_cache_control(response, public=True, max_age=31536000, immutable=True)
    return response

# 2. Nueva función de redirección a Cloudinary
def redirect_to_cloudinary(request, path):
    cloud_name = settings.CLOUDINARY_STORAGE.get('CLOUD_NAME')
    cloudinary_base_url = f"https://res.cloudinary.com/{cloud_name}/image/upload/media/"
    
    # Redirige dinámicamente al CDN de Cloudinary
    return redirect(f"{cloudinary_base_url}{path}", permanent=False)

if settings.DEBUG:
    # No usamos static(), usamos nuestra vista personalizada
    urlpatterns += [
        path(f"{settings.MEDIA_URL.lstrip('/')}<path:path>", redirect_to_cloudinary),
    ]
