import json
import logging
import smtplib
import uuid
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import IntegrityError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST
from futfem.utils import construir_url_imagen
from .models import Racha, Usuario

logger = logging.getLogger(__name__)

# Create your views here.
def login_view(request):
    if request.user.is_authenticated:
        return redirect("/")

    if request.method == "POST":
        usuario_input = (request.POST.get("usuario") or "").strip()
        password_input = request.POST.get("password") or ""

        if not usuario_input or not password_input:
            return render(
                request,
                "login.html",
                {"error": _("Introduce usuario y contraseña.")},
            )

        usuario = authenticate(
            request,
            username=usuario_input,
            password=password_input,
        )
        if usuario is None:
            return render(
                request,
                "login.html",
                {"error": _("Usuario o contraseña incorrectos")},
            )

        if not usuario.is_active:
            return render(
                request,
                "login.html",
                {"error": _("Esta cuenta ha sido desactivada.")},
            )

        login(request, usuario)
        request.session["usuario_id"] = usuario.id
        request.session["usuario_nombre"] = usuario.username
        request.session["rol_id"] = getattr(usuario, "rol", None)
        return redirect("/")

    return render(request, "login.html")

def solicitar_reset_password(request):
    if request.method == "POST":
        email_usuario = (request.POST.get("email") or "").strip().lower()
        if not email_usuario:
            return render(
                request,
                "reset_password.html",
                {"error": _("Introduce un correo electrónico válido.")},
            )

        cache_key = f"reset_pwd_cooldown:{email_usuario}"
        if cache.get(cache_key):
            return render(
                request,
                "reset_password.html",
                {
                    "error": _(
                        "Ya hemos enviado un enlace hace un momento. Espera 1 minuto antes de volver a intentarlo."
                    )
                },
            )

        usuario = Usuario.objects.filter(email__iexact=email_usuario).first()
        if not usuario:
            return render(
                request,
                "reset_password.html",
                {"error": _("No encontramos ese email.")},
            )

        nuevo_token = str(uuid.uuid4())
        usuario.token = nuevo_token
        usuario.save(update_fields=["token"])

        protocolo = "https" if request.is_secure() else "http"
        enlace = (
            f"{protocolo}://{request.get_host()}/accounts/restablecer-confirmar/{nuevo_token}/"
        )

        context = {
            "usuario": usuario.username,
            "enlace": enlace,
        }
        html_message = render_to_string("partials/email.html", context)
        plain_message = strip_tags(html_message)
        asunto = _("Restablecer Contraseña - FutFem Games")

        try:
            send_mail(
                asunto,
                plain_message,
                settings.DEFAULT_FROM_EMAIL,
                [usuario.email],
                html_message=html_message,
                fail_silently=False,
            )
            cache.set(cache_key, True, timeout=60)
            return render(
                request,
                "reset_password.html",
                {
                    "mensaje_exito": _(
                        "¡Enviado! Revisa tu bandeja de entrada (y la carpeta de spam)."
                    )
                },
            )
        except smtplib.SMTPException:
            logger.exception("Error SMTP al enviar reset password a %s", email_usuario)
            return render(
                request,
                "reset_password.html",
                {
                    "error": _(
                        "El servicio de correo está temporalmente saturado. Inténtalo de nuevo más tarde."
                    )
                },
            )
        except Exception:
            logger.exception("Error inesperado al enviar reset password a %s", email_usuario)
            return render(
                request,
                "reset_password.html",
                {
                    "error": _(
                        "Error al enviar el correo. Por favor, inténtalo más tarde."
                    )
                },
            )

    return render(request, "reset_password.html")

def confirmar_nuevo_password(request, token):
    usuario = Usuario.objects.filter(token=token).first()
    if not usuario:
        return render(
            request,
            "reset_password.html",
            {"error": _("El enlace es inválido o ha expirado.")},
        )

    if request.method == "POST":
        pass1 = request.POST.get("pass1") or ""
        pass2 = request.POST.get("pass2") or ""

        if len(pass1) < 8:
            return render(
                request,
                "nuevo_password_form.html",
                {
                    "error": _("La contraseña debe tener al menos 8 caracteres."),
                    "token": token,
                },
            )

        if pass1 != pass2:
            return render(
                request,
                "nuevo_password_form.html",
                {
                    "error": _("Las contraseñas no coinciden."),
                    "token": token,
                },
            )

        usuario.password = make_password(pass1)
        usuario.token = str(uuid.uuid4())
        usuario.save(update_fields=["password", "token"])
        return redirect("login")

    return render(request, "nuevo_password_form.html", {"token": token})

@login_required
def logout_view(request):
    logout(request)
    request.session.flush()
    return redirect("login")

@require_GET
def sesion_view(request):
    if request.user.is_authenticated:
        return JsonResponse(
            {
                "autenticado": True,
                "id": request.user.id,
                "rol": getattr(request.user, "rol", None),
                "username": request.user.username,
            }
        )

    return JsonResponse(
        {
            "autenticado": False,
            "mensaje": "No hay sesión activa",
        },
        status=200,
    )

def registro_view(request):
    if request.method == "POST":
        usuario = (request.POST.get("usuario") or "").strip()
        email_input = (request.POST.get("email") or "").strip().lower()
        password = request.POST.get("password") or ""
        password2 = request.POST.get("password2") or ""

        if not usuario or not email_input or not password:
            return render(
                request,
                "registro.html",
                {"error": _("Completa todos los campos obligatorios.")},
            )

        if len(password) < 8:
            return render(
                request,
                "registro.html",
                {"error": _("La contraseña debe tener al menos 8 caracteres.")},
            )

        if password != password2:
            return render(
                request,
                "registro.html",
                {"error": _("Las contraseñas no coinciden")},
            )

        if Usuario.objects.filter(username__iexact=usuario).exists():
            return render(
                request,
                "registro.html",
                {"error": _("El usuario ya existe")},
            )

        if Usuario.objects.filter(email__iexact=email_input).exists():
            return render(
                request,
                "registro.html",
                {"error": _("Ese correo ya está registrado")},
            )

        try:
            nuevo_usuario = Usuario.objects.create_user(
                username=usuario,
                email=email_input,
                password=password,
            )
            if hasattr(nuevo_usuario, "rol"):
                nuevo_usuario.rol = 2
                nuevo_usuario.save(update_fields=["rol"])
        except IntegrityError:
            return render(
                request,
                "registro.html",
                {"error": _("El usuario ya existe")},
            )

        return redirect("/accounts/login/")

    return render(request, "registro.html")

def online(request):
    return render(request, 'online.html')

#def ranking_view(request):
#    return render(request, 'ranking.html')

#def find_user_view(request):
#    return render(request, 'findusers.html')

@require_GET
def api_rankings(request):
    juego_param = request.GET.get("juego", "all")

    query = Racha.objects.select_related(
        "usuario__equipo_favorito",
        "juego",
    )

    if juego_param != "all":
        try:
            juego_id = int(juego_param)
        except ValueError:
            return JsonResponse({"error": "Parámetro 'juego' inválido"}, status=400)
        query = query.filter(juego_id=juego_id)

    rankings = list(query.order_by("-mejor_racha")[:10])
    data = []

    for r in rankings:
        equipo = r.usuario.equipo_favorito
        color = None
        if equipo and equipo.escudo:
            foto_url = equipo.escudo
            color = getattr(equipo, "color", None)
        else:
            foto_url = "/static/img/default-avatar.png"

        data.append(
            {
                "username": r.usuario.username,
                "nombre_juego": r.juego.nombre,
                "mejor_racha": r.mejor_racha,
                "foto_perfil": construir_url_imagen(foto_url),
                "equipo-color": color,
                "es_jugadora": r.usuario.es_jugadora,
                "miembro": r.usuario.is_staff or r.usuario.is_superuser,
            }
        )

    return JsonResponse(data, safe=False)

@require_GET
def usuarioxnombre(request):
    nombre = (request.GET.get("nombre") or "").strip()
    if not nombre:
        return JsonResponse({"error": "Falta el parámetro nombre"}, status=400)

    usuarios_qs = (
        Usuario.objects.filter(username__icontains=nombre)
        .select_related("jugadora_favorita")[:10]
    )

    data = [
        {
            "id": u.id,
            "usuario": u.username,
            "Nombre": u.first_name,
            "Apellidos": u.last_name,
            "jugadora_favorita": (
                construir_url_imagen(u.jugadora_favorita.imagen)
                if u.jugadora_favorita and u.jugadora_favorita.imagen
                else None
            ),
            "es_jugadora": u.es_jugadora,
            "miembro": u.is_staff or u.is_superuser,
        }
        for u in usuarios_qs
    ]

    return JsonResponse(data, safe=False)

@login_required
@require_GET
def perfil_view(request, username=None):
    if username:
        usuario_obj = get_object_or_404(
            Usuario.objects.select_related("jugadora_favorita"),
            username=username,
        )
    else:
        usuario_obj = get_object_or_404(
            Usuario.objects.select_related("jugadora_favorita"),
            pk=request.user.pk,
        )

    es_propio = request.user.pk == usuario_obj.pk

    context = {
        "usuario": usuario_obj,
        "jugadora_favorita": usuario_obj.jugadora_favorita,
        "es_propio": es_propio,
        "es_jugadora": usuario_obj.es_jugadora,
        "miembro": usuario_obj.is_staff or usuario_obj.is_superuser,
    }
    return render(request, "perfil.html", context)

@require_GET
def obtener_rachas(request):
    usuario_raw = request.GET.get("usuario")
    juego_raw = request.GET.get("juego")

    if not usuario_raw:
        return JsonResponse({"error": "Falta usuario"}, status=400)

    try:
        usuario_id = int(usuario_raw)
    except ValueError:
        return JsonResponse({"error": "ID de usuario inválido"}, status=400)

    filtros = {"usuario_id": usuario_id}
    juego_id = None
    if juego_raw:
        try:
            juego_id = int(juego_raw)
        except ValueError:
            return JsonResponse({"error": "ID de juego inválido"}, status=400)
        filtros["juego_id"] = juego_id

    rachas_qs = (
        Racha.objects.filter(**filtros)
        .select_related("juego")
        .values(
            "usuario_id",
            "racha_actual",
            "mejor_racha",
            "ultima_vez_jugado",
            "juego__id",
            "juego__nombre",
            "juego__slug",
        )
    )

    data = [
        {
            "usuario_id": r["usuario_id"],
            "racha_actual": r["racha_actual"],
            "mejor_racha": r["mejor_racha"],
            "juego": {
                "id": r["juego__id"],
                "nombre": r["juego__nombre"],
                "slug": r["juego__slug"],
            },
            "ultima_vez_jugado": r["ultima_vez_jugado"],
        }
        for r in rachas_qs
    ]

    if not data and juego_id is not None:
        return JsonResponse(
            [
                {
                    "usuario_id": usuario_id,
                    "racha_actual": 0,
                    "mejor_racha": 0,
                    "ultima_respuesta": None,
                    "juego": {"id": juego_id, "nombre": "", "slug": ""},
                }
            ],
            safe=False,
        )

    return JsonResponse(data, safe=False)

def email(request):
    return render(request, 'partials/email.html')

@login_required
@require_POST
def juego_racha(request):
    try:
        racha_actual = int(request.POST.get("racha", 0))
        juego_raw = request.POST.get("juego")
        if not juego_raw:
            return JsonResponse({"error": "Falta el parámetro 'juego'"}, status=400)
        juego_id = int(juego_raw)
        ultima_respuesta = request.POST.get("last_answer")

        mejor_racha_input = request.POST.get("mejor_racha")
        mejor_racha_val = (
            int(mejor_racha_input)
            if mejor_racha_input not in (None, "")
            else racha_actual
        )

        if racha_actual < 0 or mejor_racha_val < 0:
            return JsonResponse({"error": "Valores de racha inválidos"}, status=400)

        usuario_id = request.user.pk
        racha_obj = Racha.objects.filter(
            usuario_id=usuario_id,
            juego_id=juego_id,
        ).first()

        if racha_obj:
            racha_obj.racha_actual = racha_actual
            racha_obj.ultima_vez_jugado = (
                timezone.now() if ultima_respuesta else None
            )
            if mejor_racha_val > racha_obj.mejor_racha:
                racha_obj.mejor_racha = mejor_racha_val
            if ultima_respuesta:
                racha_obj.ultima_respuesta = ultima_respuesta
            racha_obj.save()
        else:
            Racha.objects.create(
                usuario_id=usuario_id,
                juego_id=juego_id,
                racha_actual=racha_actual,
                mejor_racha=max(mejor_racha_val, racha_actual),
                ultima_respuesta=ultima_respuesta,
                ultima_vez_jugado=timezone.now() if ultima_respuesta else None,
            )

        return JsonResponse(
            {
                "success": True,
                "racha_actual": racha_actual,
                "mejor_racha": max(mejor_racha_val, racha_actual),
            }
        )

    except (ValueError, TypeError):
        return JsonResponse({"error": "Datos inválidos"}, status=400)
    except Exception:
        logger.exception("Error en juego_racha para usuario %s", request.user.pk)
        return JsonResponse({"error": "Error interno al guardar racha"}, status=500)

@require_GET
def obtener_ultima_respuesta(request):
    usuario_raw = request.GET.get("usuario")
    juego_raw = request.GET.get("juego")

    if not usuario_raw or not juego_raw:
        return JsonResponse(
            {"error": "Faltan parámetros usuario o juego"},
            status=400,
        )

    try:
        usuario_id = int(usuario_raw)
        juego_id = int(juego_raw)
    except ValueError:
        return JsonResponse({"error": "Parámetros inválidos"}, status=400)

    racha = (
        Racha.objects.filter(usuario_id=usuario_id, juego_id=juego_id)
        .values("ultima_respuesta", "ultima_vez_jugado")
        .first()
    )

    return JsonResponse(
        {
            "usuario_id": usuario_id,
            "juego_id": juego_id,
            "ultima_respuesta": racha["ultima_respuesta"] if racha else None,
            "ultima_vez_jugado": racha["ultima_vez_jugado"] if racha else None,
        }
    )

@login_required
def actualizar_jugadora_favorita(request):
    if request.method != "PUT":
        return JsonResponse({"status": "error", "message": "Método no permitido"}, status=405)

    try:
        data = json.loads(request.body or "{}")
        jugadora_id = data.get("jugadora")

        usuario = request.user
        usuario.jugadora_favorita_id = jugadora_id
        usuario.save(update_fields=["jugadora_favorita"])

        return JsonResponse({"status": "ok", "message": "Actualizado correctamente"})
    except json.JSONDecodeError:
        return JsonResponse({"status": "error", "message": "JSON inválido"}, status=400)
    except Exception:
        logger.exception("Error actualizando jugadora favorita para usuario %s", request.user.pk)
        return JsonResponse({"status": "error", "message": "Error al actualizar"}, status=400)

@login_required
def actualizar_perfil(request):
    if request.method != "PUT":
        return JsonResponse({"status": "error", "message": "Método no permitido"}, status=405)

    try:
        data = json.loads(request.body or "{}")
        campo = data.get("campo")
        valor = data.get("valor")
        usuario = request.user

        if campo in ["username", "first_name", "last_name"]:
            nuevo_valor = (valor or "").strip()
            if campo == "username":
                if not nuevo_valor:
                    return JsonResponse(
                        {"status": "error", "message": "Username no válido"},
                        status=400,
                    )
                if (
                    Usuario.objects.filter(username__iexact=nuevo_valor)
                    .exclude(pk=usuario.pk)
                    .exists()
                ):
                    return JsonResponse(
                        {"status": "error", "message": "Username ya ocupado"},
                        status=400,
                    )

            setattr(usuario, campo, nuevo_valor)
            usuario.save(update_fields=[campo])
            return JsonResponse({"status": "ok", "reload": campo == "username"})

        if campo == "jugadora_favorita":
            usuario.jugadora_favorita_id = data.get("jugadora_id")
            usuario.save(update_fields=["jugadora_favorita"])
            return JsonResponse({"status": "ok", "reload": True})

        if campo == "equipo_favorito":
            usuario.equipo_favorito_id = data.get("equipo_id")
            usuario.save(update_fields=["equipo_favorito"])
            return JsonResponse({"status": "ok", "reload": True})

        return JsonResponse({"status": "error", "message": "Campo no válido"}, status=400)

    except json.JSONDecodeError:
        return JsonResponse({"status": "error", "message": "JSON inválido"}, status=400)
    except Exception:
        logger.exception("Error actualizando perfil para usuario %s", request.user.pk)
        return JsonResponse({"status": "error", "message": "Error al actualizar perfil"}, status=400)