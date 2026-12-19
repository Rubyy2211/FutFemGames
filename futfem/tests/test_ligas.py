from django.test import TestCase
from django.urls import reverse
from futfem.models import Competicion, Pais, TipoCompeticion


class TestLigasEndpoints(TestCase):
    def setUp(self):
        self.espana = Pais.objects.create(nombre="España", iso="ES")
        self.francia = Pais.objects.create(nombre="Francia", iso="FR")

        self.tipo_liga = TipoCompeticion.objects.create(nombre="Liga Nacional")
        self.tipo_copa = TipoCompeticion.objects.create(nombre="Copa Nacional")

        self.liga_f = Competicion.objects.create(
            nombre="Liga F",
            logo="ligaf.png",
            tipo=self.tipo_liga,
            pais=self.espana,
        )
        self.copa_reina = Competicion.objects.create(
            nombre="Copa de la Reina",
            logo="copa.png",
            tipo=self.tipo_copa,
            pais=self.espana,
        )
        self.premiere_ligue = Competicion.objects.create(
            nombre="Première Ligue",
            logo="premiere.png",
            tipo=self.tipo_liga,
            pais=self.francia,
        )

    def test_ligasxid_exito_y_errores(self):
        url = reverse("ligasxid")

        resp_ok = self.client.get(
            url, {"id[]": [self.liga_f.id_liga, self.premiere_ligue.id_liga]}
        )
        self.assertEqual(resp_ok.status_code, 200)
        items = resp_ok.json()["success"]
        self.assertEqual(len(items), 2)
        ids = {item["liga"] for item in items}
        self.assertEqual(ids, {self.liga_f.id_liga, self.premiere_ligue.id_liga})
        self.assertIn("logo", items[0])

        # ID inexistente devuelve 200 con lista vacía
        resp_vacio = self.client.get(url, {"id[]": [999999]})
        self.assertEqual(resp_vacio.status_code, 200)
        self.assertEqual(resp_vacio.json()["success"], [])

        # Errores de validación
        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"id[]": ["abc"]}).status_code, 400)

    def test_ligasxpais_exito_y_errores(self):
        url = reverse("ligasxpais")

        resp_ok = self.client.get(url, {"pais": self.espana.id_pais})
        self.assertEqual(resp_ok.status_code, 200)
        items = resp_ok.json()["success"]
        self.assertEqual(len(items), 2)
        ids = {item["liga"] for item in items}
        self.assertEqual(ids, {self.liga_f.id_liga, self.copa_reina.id_liga})
        tipos = {item["tipo"] for item in items}
        self.assertEqual(tipos, {self.tipo_liga.id, self.tipo_copa.id})

        # País sin ligas registradas
        pais_sin_ligas = Pais.objects.create(nombre="Portugal", iso="PT")
        resp_sin = self.client.get(url, {"pais": pais_sin_ligas.id_pais})
        self.assertEqual(resp_sin.status_code, 200)
        self.assertEqual(resp_sin.json()["success"], [])

        # Errores de validación
        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"pais": "no-num"}).status_code, 400)