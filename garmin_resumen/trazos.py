"""Detalle de las últimas carreras: forma de la ruta, pulso, ritmo, altitud e intensidad.

La ruta se guarda sin coordenadas: se recortan los primeros y los últimos 400 m y queda solo la
forma, encajada en un cuadro de 1000 puntos. Lo calculado se guarda en datos/trazos.json, así que
cada sincronización solo abre los FIT nuevos."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from math import cos, radians
from pathlib import Path

from .fit import A_PIE, _pausas, _s, _Serie, decodificar, fit_desde_zip
from .informe import es_carrera

RAIZ = Path(__file__).resolve().parent.parent
CACHE = RAIZ / "datos" / "trazos.json"
VERSION, PUNTOS, CORTE = 3, 72, 400.0
# Umbrales genéricos de intensidad; ajústalos con variables de entorno a tu fisiología.
import os as _os
SUAVE = int(_os.environ.get("GARMIN_EASY_HR", "145"))
FUERTE = int(_os.environ.get("GARMIN_HARD_HR", "165"))
SEMI = 180 / 2 ** 31


def _ruta(recs: list[dict], dist: list[float]) -> dict | None:
    total = dist[-1] if dist else 0
    pts = [(dist[i], r["position_long"] * SEMI, r["position_lat"] * SEMI) for i, r in enumerate(recs)
           if isinstance(r.get("position_lat"), (int, float)) and isinstance(r.get("position_long"), (int, float))
           and CORTE <= dist[i] <= total - CORTE]
    if len(pts) < 40 or total < 1500:
        return None
    n, a, b = 110, pts[0][0], pts[-1][0]
    sel, j = [], 0
    for k in range(n):
        meta = a + (b - a) * k / (n - 1)
        while j < len(pts) - 1 and pts[j][0] < meta:
            j += 1
        sel.append(pts[j])
    f = cos(radians(sel[0][2]))
    xs, ys = [p[1] * f for p in sel], [-p[2] for p in sel]
    x0, y0, lado = min(xs), min(ys), max(max(xs) - min(xs), max(ys) - min(ys))
    if lado <= 0:
        return None
    e = 1000 / lado
    return {"w": round((max(xs) - x0) * e), "h": round((max(ys) - y0) * e),
            "p": [v for x, y in zip(xs, ys) for v in (round((x - x0) * e), round((y - y0) * e))]}


def trazo(fit: bytes) -> dict | None:
    msgs, _ = decodificar(fit)
    recs = [r for r in msgs.get("record_mesgs", []) if isinstance(r.get("timestamp"), datetime)]
    if len(recs) < 60:
        return None
    ses = (msgs.get("session_mesgs") or [{}])[0]
    s = _Serie(recs, _pausas(msgs.get("event_mesgs", []), recs[0]["timestamp"]), recs[0]["timestamp"], _s(ses.get("sport")) in A_PIE)
    total = s.d[-1]
    if not total:
        return None
    fc, ri, al, i0, t0 = [], [], [], 0, 0.0
    for k in range(1, PUNTOS + 1):
        d1 = total * k / PUNTOS
        t1 = s.t_en(d1) if k < PUNTOS else s.ta[-1]
        t1 = t0 if t1 is None else t1
        i1 = max(i0 + 1, min(len(s), s.idx(t1) + 1))
        h, seg = s.media(s.hr, i0, i1), (t1 - t0) / (total / PUNTOS) * 1000
        z = [x for x in s.alt_s[i0:i1] if x is not None]
        fc.append(round(h) if h else None)
        ri.append(round(seg) if 120 < seg < 1200 else None)
        al.append(round(sum(z) / len(z)) if z else None)
        i0, t0 = i1 - 1, t1
    return {"v": VERSION, "fc": fc, "r": ri, "alt": al, "ruta": _ruta(recs, s.d), "b": _bandas(s)}


def _bandas(s: _Serie) -> list[int]:
    """Segundos en suave, medio y fuerte."""
    b = [0.0, 0.0, 0.0]
    for h, dt in zip(s.hr, s.dt):
        if h and dt > 0:
            b[0 if h <= SUAVE else 1 if h <= FUERTE else 2] += dt
    return [round(x) for x in b]


def detalle(acts: list[dict], lunes: date, n: int = 14, semanas: int = 8) -> tuple[list[dict], list[dict]]:
    """(las últimas n carreras, minutos suaves, medios y fuertes de las últimas semanas, la más reciente primero)."""
    try:
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cache = {}
    car = [a for a in sorted(acts, key=lambda a: a["inicio_local"], reverse=True) if es_carrera(a["tipo"]) and (a.get("dist") or 0) >= 800]
    desde = (lunes - timedelta(weeks=semanas - 1)).isoformat()
    nueva, filas = {}, []
    sem = [{"ini": (lunes - timedelta(weeks=k)).isoformat(), "b": [0.0, 0.0, 0.0]} for k in range(semanas)]
    for i, a in enumerate(car):
        dia = a["inicio_local"][:10]
        if i >= n and dia < desde:
            break
        k = str(a["id"])
        t = cache.get(k)
        if not isinstance(t, dict) or t.get("v") != VERSION or (i < n and "r" not in t):
            try:
                t = trazo(fit_desde_zip((RAIZ / a["archivo_fit"]).read_bytes()))
            except Exception as e:  # noqa: BLE001 - un FIT raro no debe parar la sincronización
                print(f"  trazo {k}: {type(e).__name__}: {e}")
                t = None
        if t:
            nueva[k] = t if i < n else {"v": VERSION, "b": t["b"]}
            w = (lunes - date.fromisoformat(dia)).days
            w = 0 if w <= 0 else (w + 6) // 7
            if w < semanas:
                for q in range(3):
                    sem[w]["b"][q] += t["b"][q] / 60
        if i < n:
            filas.append(_fila(a, t or {}))
    texto = json.dumps(nueva, ensure_ascii=False, separators=(",", ":")) + "\n"
    if not CACHE.exists() or CACHE.read_text(encoding="utf-8") != texto:
        CACHE.write_text(texto, encoding="utf-8")
    for w in sem:
        w["b"] = [round(x) for x in w["b"]]
    return filas, sem


def _detalle(a: dict) -> dict:
    p = RAIZ / "datos" / "actividades" / a["inicio_local"][:4] / f"{a['id']}.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("act") or {}
    except (OSError, ValueError):
        return {}


def _fila(a: dict, t: dict) -> dict:
    d = _detalle(a)
    f = d.get("fit") or {}
    parc = f.get("vueltas") if f.get("vueltas_son_km") else f.get("parciales_km")

    def r(x, n=0):
        return None if x is None else (round(x, n) if n else round(x))
    return {"id": a["id"], "f": a["inicio_local"][:10], "h": a["inicio_local"][11:16], "n": a.get("nombre"),
            "km": r((a.get("dist") or 0) / 1000, 2), "t": r(a.get("tiempo")), "fc": r(a.get("fc")), "fcm": r(a.get("fc_max")),
            "carga": r(a.get("carga")), "sube": r(a.get("sube")), "cad": r(a.get("cad")), "kcal": r(d.get("kcal")),
            "te": [r(a.get("te_aer"), 1), r(a.get("te_ana"), 1)], "der": r(f.get("deriva_pct"), 1),
            "mejor": r((f.get("mejor_km") or {}).get("tiempo")), "z": (f.get("zonas") or {}).get("pct"),
            "zl": (f.get("zonas") or {}).get("limites"),
            "parc": [[r(v["tiempo"]), r(v.get("fc")), r(v["dist"])] for v in (parc or []) if (v.get("dist") or 0) >= 100][:50],
            "fcs": t.get("fc"), "rs": t.get("r"), "alt": t.get("alt"), "ruta": t.get("ruta")}
