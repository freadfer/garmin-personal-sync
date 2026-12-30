import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import sync
from garmin_resumen import trazos


class TestOpciones(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = raiz = Path(tmp.name)
        for nombre, valor in {"RAIZ": raiz, "DATOS": raiz / "datos", "RESUMEN": raiz / "resumen",
                              "ESTADO": raiz / "datos/estado.json", "INDICE": raiz / "datos/actividades.json"}.items():
            parche = mock.patch.object(sync, nombre, valor)
            parche.start()
            self.addCleanup(parche.stop)
        for nombre, valor in {"RAIZ": raiz, "CACHE": raiz / "datos/trazos.json"}.items():
            parche = mock.patch.object(trazos, nombre, valor)
            parche.start()
            self.addCleanup(parche.stop)

    def correr(self, *args):
        with redirect_stdout(io.StringIO()):
            return sync.main(list(args))

    def test_solo_resumen_no_conecta(self):
        sync.guardar(sync.INDICE, [{"id": 1, "nombre": "Rodaje inventado", "tipo": "running",
                                    "inicio_local": "2026-01-15 08:30:00", "dist": 5000, "tiempo": 1800,
                                    "archivo_md": "actividades/2026/inventada.md"}])
        with mock.patch.object(sync, "cliente", side_effect=AssertionError("no debe conectar")):
            self.assertEqual(self.correr("--solo-resumen"), 0)
        self.assertTrue((self.raiz / "resumen/ULTIMO.md").exists())
        self.assertEqual(json.loads(sync.INDICE.read_text(encoding="utf-8"))[0]["id"], 1)

    def test_solo_resumen_sin_datos_no_escribe(self):
        self.assertEqual(self.correr("--solo-resumen"), 1)
        self.assertEqual(list(self.raiz.iterdir()), [])

    def test_dias_debe_ser_positivo(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            sync.leer_opciones(["--dias", "0"])
        self.assertEqual(sync.leer_opciones(["--dias", "60"]).dias, 60)


if __name__ == "__main__":
    unittest.main()
