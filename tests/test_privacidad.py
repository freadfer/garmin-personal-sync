import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sync
from garmin_resumen import trazos

GRADO = 2 ** 31 / 180


class TestRuta(unittest.TestCase):
    """Datos inventados: una recta de 3 km con un quiebro solo en los primeros y últimos metros."""

    def setUp(self):
        self.dist = [i * 10.0 for i in range(301)]
        self.recs = []
        for d in self.dist:
            desvio = 0.01 if d < 390 or d > 2610 else 0.0
            self.recs.append({"position_lat": (10 + d / 111_000) * GRADO, "position_long": (20 + desvio) * GRADO})

    def test_recorta_salida_y_llegada(self):
        ruta = trazos._ruta(self.recs, self.dist)
        self.assertEqual(ruta["w"], 0)  # el quiebro de los extremos no aparece

    def test_no_guarda_coordenadas(self):
        ruta = trazos._ruta(self.recs, self.dist)
        self.assertEqual(set(ruta), {"w", "h", "p"})
        self.assertTrue(all(isinstance(v, int) and 0 <= v <= 1000 for v in ruta["p"]))

    def test_carrera_corta_sin_ruta(self):
        self.assertIsNone(trazos._ruta(self.recs[:140], self.dist[:140]))


class TestSinClave(unittest.TestCase):
    def test_avisa_y_no_se_cae(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            datos = raiz / "datos"
            rutas = mock.patch.multiple(sync, RAIZ=raiz, DATOS=datos, RESUMEN=raiz / "resumen",
                                        ESTADO=datos / "estado.json", INDICE=datos / "actividades.json")
            entorno = {k: v for k, v in os.environ.items() if k != "GARMIN_PERSONAL_API_KEY"}
            with rutas, mock.patch.object(trazos, "CACHE", datos / "trazos.json"), \
                    mock.patch.dict(os.environ, entorno, clear=True), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(sync.main([]), 1)
            self.assertIn("GARMIN_PERSONAL_API_KEY", (raiz / "resumen" / "ULTIMO.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
