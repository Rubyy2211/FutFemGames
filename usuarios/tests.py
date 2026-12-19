from django.test import TestCase
import json
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from futfem.models import Equipo, Juego, Jugadora, Pais
from usuarios.models import Racha
# Create your tests here.
Usuario = get_user_model()


class TestUsuariosViews(TestCase):
    def setUp(self):
        self.pais = Pais.objects.create(nombre="España", iso="ES")
        self.equipo = Equipo.objects.create(
            nombre="Levante UD",
            escudo="levante.png",
            pais=self.pais,
            color="#00529F",
            latitud=39.49,
            longitud=-0.36,
        )
        self.jugadora = Jugadora.objects.create(
            id_jugadora=101,
            Nombre="Alba",
            Apellidos="Redondo",
            Apodo=" Alba",
        )
        self.juego = Juego.objects.create(
            nombre="Wordle",
            slug="wordle",
        )

        self.usuario = Usuario.objects.create_user(
            username="ruby_test",
            email="ruby@example.com",
            password="Password123!",
        )
        self.usuario.first_name = "Rubén"
        self.usuario.equipo_favorito = self.equipo
        self.usuario.save(update_fields=["first_name", "equipo_favorito"])

        self.otro_usuario = Usuario.objects.create_user(
            username="otro_user",
            email="otro@example.com",
            password="Password123!",
        )

        self.racha = Racha.objects.create(
            usuario=self.usuario,
            juego=self.juego,
            racha_actual=3,
            mejor_racha=7,
            ultima_respuesta="Alexia",
        )

    def test_sesion_view_autenticado_y_anonimo(self):
        url = reverse("sesion")

        resp_anon = self.client.get(url)
        self.assertEqual(resp_anon.status_code, 200)
        self.assertFalse(resp_anon.json()["autenticado"])

        self.client.force_login(self.usuario)
        resp_auth = self.client.get(url)
        self.assertEqual(resp_auth.status_code, 200)
        data = resp_auth.json()
        self.assertTrue(data["autenticado"])
        self.assertEqual(data["id"], self.usuario.id)
        self.assertEqual(data["username"], "ruby_test")

    def test_registro_view_validaciones_y_alta(self):
        url = reverse("registro")

        # Contraseña corta
        resp_corta = self.client.post(
            url,
            {
                "usuario": "nuevo_user",
                "email": "nuevo@example.com",
                "password": "123",
                "password2": "123",
            },
        )
        self.assertEqual(resp_corta.status_code, 200)
        self.assertIn("error", resp_corta.context)

        # Contraseñas distintas
        resp_diff = self.client.post(
            url,
            {
                "usuario": "nuevo_user",
                "email": "nuevo@example.com",
                "password": "Password123!",
                "password2": "OtraPassword123!",
            },
        )
        self.assertEqual(resp_diff.status_code, 200)
        self.assertIn("error", resp_diff.context)

        # Usuario duplicado
        resp_dup = self.client.post(
            url,
            {
                "usuario": "RUBY_TEST",
                "email": "otro_nuevo@example.com",
                "password": "Password123!",
                "password2": "Password123!",
            },
        )
        self.assertEqual(resp_dup.status_code, 200)
        self.assertIn("error", resp_dup.context)

        # Alta correcta
        resp_ok = self.client.post(
            url,
            {
                "usuario": "nuevo_user",
                "email": "nuevo@example.com",
                "password": "Password123!",
                "password2": "Password123!",
            },
        )
        self.assertEqual(resp_ok.status_code, 302, msg=f"Contexto inesperado: {resp_ok.context.get('error') if resp_ok.context else None}",)
        self.assertTrue(Usuario.objects.filter(username="nuevo_user").exists())

    def test_api_rankings_filtros_y_errores(self):
        url = reverse("api_rankings")

        resp_all = self.client.get(url)
        self.assertEqual(resp_all.status_code, 200)
        data_all = resp_all.json()
        self.assertEqual(len(data_all), 1)
        self.assertEqual(data_all[0]["username"], "ruby_test")
        self.assertEqual(data_all[0]["equipo-color"], "#00529F")

        resp_juego = self.client.get(url, {"juego": self.juego.id})
        self.assertEqual(resp_juego.status_code, 200)
        self.assertEqual(len(resp_juego.json()), 1)

        resp_bad = self.client.get(url, {"juego": "abc"})
        self.assertEqual(resp_bad.status_code, 400)

    def test_usuarioxnombre(self):
        url = reverse("usuarioxnombre")
        self.assertEqual(self.client.get(url).status_code, 400)

        resp = self.client.get(url, {"nombre": "ruby"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["usuario"], "ruby_test")

    def test_perfil_view_requiere_login_y_marca_es_propio(self):
        url_propio = reverse("perfil")
        resp_anon = self.client.get(url_propio)
        self.assertEqual(resp_anon.status_code, 302)

        self.client.force_login(self.usuario)
        resp_ok = self.client.get(url_propio)
        self.assertEqual(resp_ok.status_code, 200)
        self.assertTrue(resp_ok.context["es_propio"])

        url_ajeno = reverse("ver_perfil", kwargs={"username": "otro_user"})
        resp_ajeno = self.client.get(url_ajeno)
        self.assertEqual(resp_ajeno.status_code, 200)
        self.assertFalse(resp_ajeno.context["es_propio"])

    def test_obtener_rachas_y_ultima_respuesta(self):
        url_rachas = reverse("racha")
        self.assertEqual(self.client.get(url_rachas).status_code, 400)
        self.assertEqual(
            self.client.get(url_rachas, {"usuario": "abc"}).status_code, 400
        )

        resp = self.client.get(
            url_rachas, {"usuario": self.usuario.id, "juego": self.juego.id}
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data[0]["racha_actual"], 3)
        self.assertEqual(data[0]["mejor_racha"], 7)

        # Juego sin racha previa devuelve estructura por defecto
        juego_nuevo = Juego.objects.create(nombre="Grid", slug="grid")
        resp_def = self.client.get(
            url_rachas, {"usuario": self.usuario.id, "juego": juego_nuevo.id}
        )
        self.assertEqual(resp_def.status_code, 200)
        self.assertEqual(resp_def.json()[0]["racha_actual"], 0)

        url_ultima = reverse("ultima_respuesta")
        self.assertEqual(self.client.get(url_ultima).status_code, 400)
        resp_u = self.client.get(
            url_ultima, {"usuario": self.usuario.id, "juego": self.juego.id}
        )
        self.assertEqual(resp_u.status_code, 200)
        self.assertEqual(resp_u.json()["ultima_respuesta"], "Alexia")

    def test_juego_racha_requiere_login_y_actualiza(self):
        url = reverse("juego_racha")
        resp_anon = self.client.post(url, {"juego": self.juego.id, "racha": 5})
        self.assertEqual(resp_anon.status_code, 302)

        self.client.force_login(self.usuario)

        # Valores negativos rechazados
        resp_neg = self.client.post(url, {"juego": self.juego.id, "racha": -1})
        self.assertEqual(resp_neg.status_code, 400)

        # Actualiza racha actual pero conserva mejor_racha si es menor
        resp_ok = self.client.post(
            url,
            {
                "juego": self.juego.id,
                "racha": 2,
                "mejor_racha": 5,
                "last_answer": "Salma",
            },
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.racha.refresh_from_db()
        self.assertEqual(self.racha.racha_actual, 2)
        self.assertEqual(self.racha.mejor_racha, 7)
        self.assertEqual(self.racha.ultima_respuesta, "Salma")

    def test_actualizar_jugadora_favorita_y_perfil(self):
        url_fav = reverse("actualizar_jugadora_favorita")
        self.assertEqual(self.client.get(url_fav).status_code, 302)

        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(url_fav).status_code, 405)

        resp_fav = self.client.put(
            url_fav,
            data=json.dumps({"jugadora": self.jugadora.id_jugadora}),
            content_type="application/json",
        )
        self.assertEqual(resp_fav.status_code, 200)
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.jugadora_favorita_id, self.jugadora.id_jugadora)

        url_perfil = reverse("actualizar_perfil")
        # Username duplicado -> 400
        resp_dup = self.client.put(
            url_perfil,
            data=json.dumps({"campo": "username", "valor": "otro_user"}),
            content_type="application/json",
        )
        self.assertEqual(resp_dup.status_code, 400)

        # Campo no válido -> 400
        resp_bad = self.client.put(
            url_perfil,
            data=json.dumps({"campo": "is_superuser", "valor": True}),
            content_type="application/json",
        )
        self.assertEqual(resp_bad.status_code, 400)

        # Actualización válida de first_name
        resp_ok = self.client.put(
            url_perfil,
            data=json.dumps({"campo": "first_name", "valor": "Ruby"}),
            content_type="application/json",
        )
        self.assertEqual(resp_ok.status_code, 200)
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.first_name, "Ruby")