import unittest
from datetime import date

from garmin_resumen.util import a_fecha, f_num, f_ritmo, f_tiempo, lunes, num


class TestUtil(unittest.TestCase):
    def test_num(self):
        self.assertEqual(num("12,5"), 12.5)
        self.assertIsNone(num(True))
        self.assertIsNone(num("no es un número"))

    def test_formatos(self):
        self.assertEqual(f_tiempo(3661), "1:01:01")
        self.assertEqual(f_ritmo(300), "5:00")
        self.assertEqual(f_num(12.50, 2), "12,5")

    def test_fechas(self):
        self.assertEqual(a_fecha("2026-01-15T08:30:00"), date(2026, 1, 15))
        self.assertEqual(lunes(date(2026, 1, 15)), date(2026, 1, 12))


if __name__ == "__main__":
    unittest.main()
