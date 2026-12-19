from django.test import TestCase
from django.urls import reverse
from futfem.models import (
    Competicion,
    Equipo,
    EquipoCompeticion,
    EquipoFormacion,
    Formacion,
    Pais,
)


class TestEquiposEndpoints(TestCase):
    def setUp(self):
        self.pais = Pais.objects.create(nombre="España", iso="ES")
        self.liga_principal = Competicion.objects.create(
            nombre="Liga F",
            pais=self.pais,
            logo="ligaf.png",
        )
        self.copa = Competicion.objects.create(
            nombre="Copa de la Reina",
            pais=self.pais,
            logo="copa.png",
        )
        self.equipo1 = Equipo.objects.create(
            nombre="Levante UD",
            escudo="levante.png",
            pais=self.pais,
            color="#00529F",
            latitud=39.49,
            longitud=-0.36,
            fundacion=1909,
        )
        self.equipo2 = Equipo.objects.create(
            nombre="FC Barcelona",
            escudo="barca.png",
            pais=self.pais,
            color="#A50044",
            latitud=41.38,
            longitud=2.12,
            fundacion=1899,
        )
        # Equipo 1 con liga principal y copa
        EquipoCompeticion.objects.create(
            equipo=self.equipo1,
            competicion=self.liga_principal,
            temporada="2025-2026",
            es_principal=True,
        )
        EquipoCompeticion.objects.create(
            equipo=self.equipo1,
            competicion=self.copa,
            temporada="2025-2026",
            es_principal=False,
        )
        # Equipo 2 solo en copa (no principal) para probar el fallback
        EquipoCompeticion.objects.create(
            equipo=self.equipo2,
            competicion=self.copa,
            temporada="2025-2026",
            es_principal=False,
        )
        # Formación del equipo 1
        self.formacion = Formacion.objects.create(nombre="4-3-3")
        EquipoFormacion.objects.create(
            equipo=self.equipo1,
            formacion=self.formacion,
            temporada="2025-2026",
            es_principal=True,
        )

    def test_equipoxid_exito_y_errores(self):
        url = reverse("equipoxid")

        resp_ok = self.client.get(url, {"id": self.equipo1.id_equipo})
        self.assertEqual(resp_ok.status_code, 200)
        data = resp_ok.json()["success"]
        self.assertEqual(data["club"], self.equipo1.id_equipo)
        self.assertEqual(data["nombre"], "Levante UD")
        self.assertEqual(data["liga"]["id"], self.liga_principal.id_liga)
        self.assertEqual(data["formacion"]["nombre"], "4-3-3")
        self.assertEqual(len(data["competiciones"]), 2)

        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"id": "abc"}).status_code, 400)
        self.assertEqual(self.client.get(url, {"id": 99999}).status_code, 404)

    def test_equipos_por_id_lista(self):
        url = reverse("equiposxid")

        resp_ok = self.client.get(
            url, {"id[]": [self.equipo1.id_equipo, self.equipo2.id_equipo]}
        )
        self.assertEqual(resp_ok.status_code, 200)
        items = resp_ok.json()["success"]
        self.assertEqual(len(items), 2)

        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"id[]": ["mal"]}).status_code, 400)

    def test_equipos_all(self):
        url = reverse("equiposall")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        items = resp.json()["success"]
        self.assertEqual(len(items), 2)
        # Ordenado alfabéticamente por nombre
        self.assertEqual(items[0]["nombre"], "FC Barcelona")
        self.assertEqual(items[1]["nombre"], "Levante UD")

    def test_equipos_por_liga(self):
        url = reverse("equiposxliga")

        resp_ok = self.client.get(url, {"liga": self.liga_principal.id_liga})
        self.assertEqual(resp_ok.status_code, 200)
        items = resp_ok.json()["success"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], self.equipo1.id_equipo)

        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"liga": "abc"}).status_code, 400)

    def test_equipo_por_nombre(self):
        url = reverse("equipoxnombre")

        resp_ok = self.client.get(url, {"nombre": "  levante  "})
        self.assertEqual(resp_ok.status_code, 200)
        data = resp_ok.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["id_equipo"], self.equipo1.id_equipo)

        self.assertEqual(self.client.get(url).status_code, 400)
        self.assertEqual(self.client.get(url, {"nombre": "   "}).status_code, 400)