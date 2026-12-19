import json
from datetime import date
from unittest.mock import patch
from django.test import TestCase
from django.urls import reverse
from futfem.models import (
    Competicion,
    Equipo,
    EquipoCompeticion,
    Jugadora,
    JugadoraPais,
    JugadoraPosicion,
    Pais,
    Posicion,
    Trayectoria,
)


class TestJugadorasEndpoints(TestCase):
    def setUp(self):
        self.pais = Pais.objects.create(nombre="España", iso="ES")
        self.competicion = Competicion.objects.create(nombre="Liga F", pais=self.pais)
        self.equipo = Equipo.objects.create(
            nombre="Real Madrid",
            color="#FFFFFF",
            pais=self.pais,
            latitud=40.48,
            longitud=-3.68,
        )
        EquipoCompeticion.objects.create(
            equipo=self.equipo,
            competicion=self.competicion,
            temporada="2025-2026",
            es_principal=True,
        )
        self.posicion = Posicion.objects.create(
            idPosicion=1,
            abreviatura="DEL",
            nombre="Delantera",
        )
        self.jugadora = Jugadora.objects.create(
            id_jugadora=1,
            Nombre="Alexia",
            Apellidos="Putellas",
            Apodo="La Reina",
            Nacimiento=date(1994, 2, 4),
            market_value=500000,
            altura=1.73,
            pie_habil="Izquierdo",
            retiro=0,
        )
        JugadoraPais.objects.create(
            jugadora=self.jugadora,
            pais=self.pais,
            es_primaria=True,
        )
        JugadoraPosicion.objects.create(
            jugadora=self.jugadora,
            posicion=self.posicion,
            es_primaria=True,
        )
        Trayectoria.objects.create(
            jugadora=self.jugadora,
            equipo=self.equipo,
            años="2021-2026",
            fecha_inicio=date(2021, 7, 1),
            equipo_actual=True,
        )

    def test_jugadoras_listado(self):
        url = reverse("jugadoras")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("success", data)
        self.assertGreaterEqual(len(data["success"]), 1)

    def test_jugadora_apodo_exito_y_errores(self):
        url = reverse("jugadora_apodo")

        resp_ok = self.client.get(url, {"id_jugadora": self.jugadora.id_jugadora})
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(resp_ok.json(), "La Reina")

        resp_sin_id = self.client.get(url)
        self.assertEqual(resp_sin_id.status_code, 400)

        resp_inexistente = self.client.get(url, {"id_jugadora": 99999})
        self.assertEqual(resp_inexistente.status_code, 404)

    def test_jugadoraxid_exito_y_invalidos(self):
        url = reverse("jugadoraxid")

        resp_ok = self.client.get(url, {"id": self.jugadora.id_jugadora})
        self.assertEqual(resp_ok.status_code, 200)
        self.assertEqual(resp_ok.json()["id_jugadora"], self.jugadora.id_jugadora)

        resp_bad = self.client.get(url, {"id": "no-es-numero"})
        self.assertEqual(resp_bad.status_code, 400)

    def test_jugadoraxnombre_palabras_desordenadas(self):
        url = reverse("jugadoraxnombre")
        response = self.client.get(url, {"nombre": "  putellas   alexia "})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertTrue(
            any(item.get("id_jugadora") == self.jugadora.id_jugadora for item in data)
        )

    def test_jugadora_trayectoria_y_companeras(self):
        companera = Jugadora.objects.create(
            Nombre="Aitana",
            Apellidos="Bonmatí",
            Apodo="The Best",
            Nacimiento=date(1998, 1, 18),
        )
        Trayectoria.objects.create(
            jugadora=companera,
            equipo=self.equipo,
            años="2022-2026",
            fecha_inicio=date(2022, 1, 1),
            equipo_actual=True,
        )

        resp_tray = self.client.get(
            reverse("jugadora_trayectoria"),
            {"id": self.jugadora.id_jugadora},
        )
        self.assertEqual(resp_tray.status_code, 200)
        self.assertIsInstance(resp_tray.json(), list)

        resp_comp = self.client.get(
            reverse("jugadora_companyeras"),
            {"id_jugadora": self.jugadora.id_jugadora, "limite": 10},
        )
        self.assertEqual(resp_comp.status_code, 200)
        self.assertIsInstance(resp_comp.json(), list)

    def test_jugadora_pais_y_datos(self):
        resp_pais = self.client.get(
            reverse("jugadora_pais"),
            {"id": self.jugadora.id_jugadora},
        )
        self.assertEqual(resp_pais.status_code, 200)
        self.assertEqual(resp_pais.json()["Pais"], self.pais.id_pais)

        resp_datos = self.client.get(
            reverse("jugadora_datos"),
            {"id": self.jugadora.id_jugadora},
        )
        self.assertEqual(resp_datos.status_code, 200)
        self.assertIn("success", resp_datos.json())

    def test_jugadora_aleatoria_y_random_player(self):
        resp_aleatoria = self.client.get(
            reverse("jugadora_aleatoria"),
            {
                "nacionalidades[]": [self.pais.id_pais],
                "equipos[]": [self.equipo.id_equipo],
                "ligas[]": [self.competicion.id_liga],
            },
        )
        self.assertEqual(resp_aleatoria.status_code, 200)

        resp_random = self.client.get(reverse("random_player"))
        self.assertEqual(resp_random.status_code, 200)
        self.assertEqual(resp_random.json()["market_value"], 500000)

    def test_jugadoras_por_equipo_y_temporada(self):
        url = reverse("jugadorasxequipo_temporada")
        response = self.client.get(
            url,
            {"equipo": self.equipo.id_equipo, "temporada": "2023"},
        )
        self.assertEqual(response.status_code, 200)

    def test_jugadora_trofeos_individuales_sin_parametro(self):
        url = reverse("jugadora_trofeos_individuales")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 400)

    @patch("futfem.views.api.obtener_valor_mercado_desde_url")
    def test_valor_mercado_payload_valido(self, mock_valor):
        mock_valor.return_value = {"market_value": 500000}
        url = reverse("valor_mercado")
        response = self.client.post(
            url,
            data=json.dumps({"url": "https://ejemplo.com/jugadora"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["market_value"], 500000)