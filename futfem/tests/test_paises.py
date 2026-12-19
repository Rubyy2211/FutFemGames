from django.test import TestCase
from django.urls import reverse
from futfem.models import Competicion, Pais


class TestPaisesEndpoints(TestCase):
    def setUp(self):
        self.espana = Pais.objects.create(nombre="España", iso="ES")
        self.francia = Pais.objects.create(nombre="Francia", iso="FR")
        self.alemania = Pais.objects.create(nombre="Alemania", iso="DE")

        # Solo España y Francia tienen competiciones asociadas
        Competicion.objects.create(nombre="Liga F", pais=self.espana)
        Competicion.objects.create(nombre="Première Ligue", pais=self.francia)

    def test_paisesxid_exito_y_errores(self):
        url = reverse("paisesxid")

        resp_ok = self.client.get(
            url, {"id[]": [self.espana.id_pais, self.francia.id_pais]}
        )
        self.assertEqual(resp_ok.status_code, 200)
        items = resp_ok.json()["success"]
        self.assertEqual(len(items), 2)
        ids_devueltos = {item["pais"] for item in items}
        self.assertEqual(ids_devueltos, {self.espana.id_pais, self.francia.id_pais})

        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"id[]": ["no-num"]}).status_code, 400)

    def test_paisesall_ordenado(self):
        url = reverse("paisesall")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        items = resp.json()["success"]
        self.assertEqual(len(items), 3)
        self.assertEqual(
            [item["nombre"] for item in items],
            ["Alemania", "España", "Francia"],
        )

    def test_paisxnombre_directo_e_iso(self):
        url = reverse("paisxnombre")

        # Búsqueda por nombre en español
        resp_es = self.client.get(url, {"nombre": "espa"})
        self.assertEqual(resp_es.status_code, 200)
        data_es = resp_es.json()
        self.assertTrue(any(p["pais"] == self.espana.id_pais for p in data_es))

        # Búsqueda exacta por ISO (insensible a mayúsculas)
        resp_iso = self.client.get(url, {"nombre": "fr"})
        self.assertEqual(resp_iso.status_code, 200)
        data_iso = resp_iso.json()
        self.assertEqual(len(data_iso), 1)
        self.assertEqual(data_iso[0]["pais"], self.francia.id_pais)
        self.assertEqual(data_iso[0]["iso"], "fr")

        # Errores con parámetro vacío
        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"nombre": "   "}).status_code, 400)

    def test_paisxnombre_fuzzy_pycountry(self):
        url = reverse("paisxnombre")
        # "Germany" no está literal en "Alemania", pero pycountry lo resuelve por ISO "DE"
        resp = self.client.get(url, {"nombre": "germany"})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(any(p["pais"] == self.alemania.id_pais for p in data))

    def test_obtener_paises_con_ligas(self):
        url = reverse("paisesconligas")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        ids = {item["id_pais"] for item in data}
        self.assertEqual(ids, {self.espana.id_pais, self.francia.id_pais})
        self.assertNotIn(self.alemania.id_pais, ids)