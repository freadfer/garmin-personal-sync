"""Utilidades de formato (español) y de acceso flexible a JSON."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable
from zoneinfo import ZoneInfo
import os

# Zona horaria configurable; Europe/Madrid es solo el valor por defecto.
MADRID = ZoneInfo(os.environ.get("GARMIN_SYNC_TIMEZONE", "Europe/Madrid"))
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def num(x: Any) -> float | None:
    """Número o None (acepta int, float y cadenas numéricas)."""
    if isinstance(x, bool) or x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x) if x == x else None  # descarta NaN
    if isinstance(x, str):
        try:
            return float(x.replace(",", "."))
        except ValueError:
            return None
    return None


def pick(obj: Any, *keys: str, default: Any = None) -> Any:
    """Primer valor no vacío de `keys`, buscando también en diccionarios anidados."""
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if v not in (None, "", [], {}):
                return v
        for v in obj.values():
            if isinstance(v, dict):
                r = pick(v, *keys)
                if r is not None:
                    return r
    return default


def as_list(obj: Any, *keys: str) -> list:
    """Devuelve una lista: el propio objeto si ya lo es, o la primera lista de `keys`."""
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, list):
                return v
        for v in obj.values():
            if isinstance(v, list) and v and isinstance(v[0], dict):
                return v
    return []


def f_tiempo(seg: float | None) -> str:
    if seg is None:
        return "–"
    seg = int(round(seg))
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def f_ritmo(seg_km: float | None) -> str:
    if not seg_km or seg_km <= 0 or seg_km > 3600:
        return "–"
    seg_km = int(round(seg_km))
    return f"{seg_km // 60}:{seg_km % 60:02d}"


def f_num(x: float | None, dec: int = 1) -> str:
    if x is None:
        return "–"
    s = f"{x:.{dec}f}"
    if dec and "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ",")


def f_km(metros: float | None) -> str:
    return "–" if metros is None else f"{metros / 1000:.2f}".replace(".", ",")


def f_miles(n: float | None) -> str:
    if n is None:
        return "–"
    return f"{int(round(n)):,}".replace(",", ".")


def f_fecha(d: date) -> str:
    return f"{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1]}"


def f_fecha_larga(d: date) -> str:
    return f"{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1]} {d.year}"


def a_fecha(s: Any) -> date | None:
    if isinstance(s, datetime):
        return s.date()
    if isinstance(s, date):
        return s
    if isinstance(s, str) and len(s) >= 10:
        try:
            return date.fromisoformat(s[:10])
        except ValueError:
            return None
    return None


def a_fechahora(s: Any) -> datetime | None:
    if isinstance(s, datetime):
        return s
    if isinstance(s, str) and len(s) >= 16:
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00").replace(" ", "T")[:19])
        except ValueError:
            return None
    return None


def lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


def rango(ini: date, fin: date, paso: int) -> Iterable[tuple[date, date]]:
    """Ventanas [a, b] de como mucho `paso` días."""
    a = ini
    while a <= fin:
        b = min(fin, a + timedelta(days=paso - 1))
        yield a, b
        a = b + timedelta(days=1)


def ahora_madrid() -> datetime:
    return datetime.now(MADRID)
