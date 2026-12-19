from datetime import date
from django.test import TestCase
from django.urls import reverse
from futfem.models import Jugadora, JugadoraPosicion, Posicion
from futfem.views.posiciones import posicion_to_dict


class TestPosicionesEndpoints(TestCase):
    def setUp(self):
        self.padre = Posicion.objects.create(
            idPosicion=10,
            nombre="Centrocampista",
            abreviatura="MC",
        )
        self.hija = Posicion.objects.create(
            idPosicion=11,
            nombre="Interior",
            abreviatura="INT",
            idPosicionPadre=self.padre,
        )
        self.delantera = Posicion.objects.create(
            idPosicion=20,
            nombre="Delantera",
            abreviatura="DEL",
        )

        self.jugadora = Jugadora.objects.create(
            id_jugadora=50,
            Nombre="Alexia",
            Apellidos="Putellas",
            Apodo="La Reina",
            Nacimiento=date(1994, 2, 4),
        )
        JugadoraPosicion.objects.create(
            jugadora=self.jugadora,
            posicion=self.hija,
            es_primaria=True,
        )
        JugadoraPosicion.objects.create(
            jugadora=self.jugadora,
            posicion=self.delantera,
            es_primaria=False,
        )

    def test_posicion_to_dict_helper(self):
        self.assertIsNone(posicion_to_dict(None))

        sin_padre = posicion_to_dict(self.padre)
        self.assertEqual(sin_padre["id"], 10)
        self.assertIsNone(sin_padre["PosicionPadre"])

        con_padre = posicion_to_dict(self.hija)
        self.assertEqual(con_padre["id"], 11)
        self.assertEqual(con_padre["PosicionPadre"]["id"], 10)
        self.assertEqual(con_padre["PosicionPadre"]["abreviatura"], "MC")

    def test_posiciones_all_ordenado(self):
        url = reverse("posicionesall")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        items = resp.json()["success"]
        self.assertEqual(len(items), 3)
        self.assertEqual(
            [item["nombre"] for item in items],
            ["Centrocampista", "Delantera", "Interior"],
        )
        hija_item = next(i for i in items if i["id"] == 11)
        self.assertEqual(hija_item["idPosicionPadre"], 10)

    def test_posicion_por_jugadora_exito_y_errores(self):
        url = reverse("posicionxjugadora")

        resp_ok = self.client.get(url, {"id": self.jugadora.id_jugadora})
        self.assertEqual(resp_ok.status_code, 200)
        items = resp_ok.json()["success"]
        ids = {item["Posicion"] for item in items}
        self.assertEqual(ids, {self.hija.idPosicion, self.delantera.idPosicion})

        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"id": "abc"}).status_code, 400)
        self.assertEqual(self.client.get(url, {"id": 999999}).status_code, 404)

    def test_posicionxnombre_busqueda_y_errores(self):
        url = reverse("posicionxnombre")

        resp_nombre = self.client.get(url, {"nombre": "  interior  "})
        self.assertEqual(resp_nombre.status_code, 200)
        data = resp_nombre.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["id_posicion"], 11)

        resp_abrev = self.client.get(url, {"nombre": "DEL"})
        self.assertEqual(resp_abrev.status_code, 200)
        self.assertTrue(any(p["id_posicion"] == 20 for p in resp_abrev.json()))

        resp_vacio = self.client.get(url, {"nombre": "no-existe-xyz"})
        self.assertEqual(resp_vacio.status_code, 200)
        self.assertEqual(resp_vacio.json(), [])

        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"nombre": "   "}).status_code, 400)