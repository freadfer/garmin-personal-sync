"""Análisis de un archivo FIT de Garmin (el original del reloj).

Distancia, tiempo y ritmo salen de los mensajes de sesión y de vuelta del propio
FIT, que son los mismos números que enseña Garmin Connect. Los registros segundo a
segundo solo se usan para la forma de los parciales, el pulso, las zonas, la deriva,
las paradas y el mejor kilómetro.
"""
from __future__ import annotations

import io
import zipfile
from datetime import datetime
from typing import Any

from garmin_fit_sdk import Decoder, Stream

from .util import num

A_PIE = {"running", "walking", "hiking", "trail_running", "track_running"}
PAUSA = {"stop", "stop_all", "stop_disable", "stop_disable_all"}

EJERCICIOS = {
    "squat": "Sentadilla", "lunge": "Zancada", "deadlift": "Peso muerto", "push_up": "Flexiones",
    "pull_up": "Dominadas", "row": "Remo", "bench_press": "Press de banca", "shoulder_press": "Press de hombro",
    "plank": "Plancha", "crunch": "Abdominales", "sit_up": "Abdominales", "core": "Core",
    "hip_raise": "Puente de glúteo", "hip_stability": "Estabilidad de cadera", "calf_raise": "Gemelos",
    "leg_curl": "Curl femoral", "leg_raise": "Elevación de piernas", "carry": "Porteo", "plyo": "Pliometría",
    "total_body": "Cuerpo completo", "cardio": "Cardio", "curl": "Curl de bíceps", "lateral_raise": "Elevación lateral",
    "tricep_extension": "Tríceps", "flye": "Aperturas", "shrug": "Encogimientos", "olympic_lift": "Halterofilia",
    "hip_swing": "Kettlebell swing", "chop": "Leñador", "run": "Carrera", "sled": "Trineo", "battle_rope": "Cuerdas",
    "warm_up": "Calentamiento", "sandbag": "Saco", "bike": "Bici", "elliptical": "Elíptica", "indoor_row": "Remo ergómetro",
}


def fit_desde_zip(data: bytes) -> bytes:
    """El servicio de descarga devuelve un ZIP con el .fit original dentro."""
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for n in z.namelist():
                if n.lower().endswith(".fit"):
                    return z.read(n)
        raise ValueError("el ZIP no contiene ningún .fit")
    return data


def decodificar(fit: bytes) -> tuple[dict, list]:
    dec = Decoder(Stream.from_byte_array(bytearray(fit)))
    return dec.read(convert_datetimes_to_dates=True, convert_types_to_strings=True,
                    expand_components=True, merge_heart_rates=True)


def _s(x: Any) -> str:
    if isinstance(x, list):
        x = next((v for v in x if v not in (None, "")), "")
    return str(x) if x is not None else ""


def _pausas(eventos: list[dict], t0: datetime) -> list[tuple[float, float]]:
    out, parado = [], None
    evs = [e for e in eventos if e.get("event") == "timer" and isinstance(e.get("timestamp"), datetime)]
    for e in sorted(evs, key=lambda e: e["timestamp"]):
        s = (e["timestamp"] - t0).total_seconds()
        if e.get("event_type") in PAUSA:
            if parado is None:
                parado = s
        elif e.get("event_type") == "start" and parado is not None:
            if s > parado:
                out.append((parado, s))
            parado = None
    return out


def _solape(a: float, b: float, pausas: list[tuple[float, float]]) -> float:
    return sum(max(0.0, min(b, p1) - max(a, p0)) for p0, p1 in pausas)


def _suavizar(xs: list[float | None], v: int = 9) -> list[float | None]:
    out, h = [], v // 2
    for i in range(len(xs)):
        win = [x for x in xs[max(0, i - h): i + h + 1] if x is not None]
        out.append(sum(win) / len(win) if win else None)
    return out


class _Serie:
    """Registros ya limpios: tiempo activo, distancia, velocidad, pulso, cadencia y altitud."""

    def __init__(self, recs: list[dict], pausas: list[tuple[float, float]], t0: datetime, a_pie: bool):
        self.ta, self.dt, self.d, self.v, self.hr, self.cad, self.alt, self.temp = [], [], [], [], [], [], [], []
        ta, t_prev, d_prev = 0.0, None, 0.0
        for r in recs:
            t = (r["timestamp"] - t0).total_seconds()
            dt = 0.0
            if t_prev is not None:
                dt = max(0.0, (t - t_prev) - _solape(t_prev, t, pausas))
                if dt > 120:  # hueco sin datos: no cuenta como tiempo activo
                    dt = 0.0
            ta += dt
            d = num(r.get("distance"))
            d = d_prev if d is None or d < d_prev - 5 else d
            d_prev = d
            v = num(r.get("enhanced_speed"))
            if v is None:
                v = num(r.get("speed"))
            cad = num(r.get("cadence"))
            if cad is not None:
                cad = (cad + (num(r.get("fractional_cadence")) or 0)) * (2 if a_pie else 1)
            alt = num(r.get("enhanced_altitude"))
            if alt is None:
                alt = num(r.get("altitude"))
            hr = num(r.get("heart_rate"))
            self.ta.append(ta); self.dt.append(dt); self.d.append(d); self.v.append(v)
            self.hr.append(hr if hr and hr > 30 else None); self.cad.append(cad if cad and cad > 0 else None)
            self.alt.append(alt); self.temp.append(num(r.get("temperature")))
            t_prev = t
        self.alt_s = _suavizar(self.alt)

    def __len__(self) -> int:
        return len(self.ta)

    def media(self, arr: list, i0: int, i1: int) -> float | None:
        sw = sx = 0.0
        for i in range(i0, i1):
            if arr[i] is not None and self.dt[i] > 0:
                sw += self.dt[i]; sx += arr[i] * self.dt[i]
        return sx / sw if sw else None

    def maximo(self, arr: list, i0: int, i1: int) -> float | None:
        vals = [x for x in arr[i0:i1] if x is not None]
        return max(vals) if vals else None

    def desnivel(self, i0: int, i1: int) -> tuple[float, float]:
        sub = bajo = 0.0
        prev = None
        for j in range(i0, min(i1, len(self.alt_s))):
            a = self.alt_s[j]
            if a is None or self.ta[j] < 30:  # la altitud del GPS tarda en asentarse
                continue
            if prev is not None:
                d = a - prev
                if d > 0:
                    sub += d
                else:
                    bajo -= d
            prev = a
        return sub, bajo

    def t_en(self, dist: float) -> float | None:
        """Tiempo activo (interpolado) al pasar por `dist` metros."""
        d, ta = self.d, self.ta
        for i in range(1, len(d)):
            if d[i - 1] < dist <= d[i]:
                return ta[i - 1] + (dist - d[i - 1]) / (d[i] - d[i - 1]) * (ta[i] - ta[i - 1])
        return None

    def idx(self, t: float) -> int:
        lo, hi = 0, len(self.ta)
        while lo < hi:
            m = (lo + hi) // 2
            if self.ta[m] < t:
                lo = m + 1
            else:
                hi = m
        return lo


def _parciales_km(s: _Serie) -> list[dict]:
    out = []
    if not len(s) or not s.d[-1]:
        return out
    total = s.d[-1]
    t_prev, i_prev, k = 0.0, 0, 1
    while k * 1000 <= total + 1e-6:
        t = s.t_en(k * 1000)
        if t is None:
            break
        i = s.idx(t)
        sub, baj = s.desnivel(i_prev, i + 1)
        out.append({"km": k, "dist": 1000.0, "tiempo": t - t_prev, "fc": s.media(s.hr, i_prev, i + 1),
                    "fc_max": s.maximo(s.hr, i_prev, i + 1), "cad": s.media(s.cad, i_prev, i + 1),
                    "sube": sub, "baja": baj})
        t_prev, i_prev, k = t, i, k + 1
    resto = total - (k - 1) * 1000
    if resto >= 100:
        t = s.ta[-1]
        sub, baj = s.desnivel(i_prev, len(s))
        out.append({"km": round((k - 1) + resto / 1000, 2), "dist": resto, "tiempo": t - t_prev,
                    "fc": s.media(s.hr, i_prev, len(s)), "fc_max": s.maximo(s.hr, i_prev, len(s)),
                    "cad": s.media(s.cad, i_prev, len(s)), "sube": sub, "baja": baj, "parcial": True})
    return out


def _mejor(s: _Serie, metros: float) -> dict | None:
    d, ta = s.d, s.ta
    if not len(s) or d[-1] < metros * 1.05:
        return None
    best, j = None, 0
    for i in range(len(d)):
        while j < len(d) and d[j] - d[i] < metros:
            j += 1
        if j >= len(d):
            break
        span = d[j] - d[j - 1]
        tj = ta[j - 1] + ((d[i] + metros - d[j - 1]) / span * (ta[j] - ta[j - 1]) if span else 0)
        t = tj - ta[i]
        if t > 0 and (best is None or t < best[0]):
            best = (t, d[i])
    if not best:
        return None
    return {"tiempo": best[0], "desde_km": round(best[1] / 1000, 1)}


def _paradas_en_marcha(s: _Serie, umbral: float = 0.5, minimo: float = 10.0) -> tuple[int, float]:
    n, total, ini = 0, 0.0, None
    for i in range(len(s)):
        quieto = s.v[i] is not None and s.v[i] < umbral
        if quieto and ini is None:
            ini = s.ta[i]
        elif not quieto and ini is not None:
            dur = s.ta[i] - ini
            if dur >= minimo:
                n += 1; total += dur
            ini = None
    return n, total


def _deriva(s: _Serie) -> float | None:
    """Desacople ritmo:pulso (%) entre la primera y la segunda mitad del tiempo en movimiento."""
    if not len(s) or s.ta[-1] < 30 * 60:
        return None
    mitad = s.ta[-1] / 2
    acc = [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]]  # suma v*dt, suma hr*dt, suma dt
    for i in range(len(s)):
        if s.v[i] is None or s.hr[i] is None or s.v[i] < 1.0 or not s.dt[i]:
            continue
        a = acc[0 if s.ta[i] <= mitad else 1]
        a[0] += s.v[i] * s.dt[i]; a[1] += s.hr[i] * s.dt[i]; a[2] += s.dt[i]
    if acc[0][2] < 600 or acc[1][2] < 600:
        return None
    ef1 = acc[0][0] / acc[0][1]
    ef2 = acc[1][0] / acc[1][1]
    return (ef1 - ef2) / ef1 * 100


def _zonas(msgs: dict, s: _Serie, zonas_api: list[int] | None, fc_max: int) -> dict | None:
    tiz = [m for m in msgs.get("time_in_zone_mesgs", []) if m.get("reference_mesg") == "session"]
    if tiz and tiz[0].get("time_in_hr_zone") and tiz[0].get("hr_zone_high_boundary"):
        t = [num(x) or 0.0 for x in tiz[0]["time_in_hr_zone"]]
        b = [int(x) for x in tiz[0]["hr_zone_high_boundary"]]
        t += [0.0] * (7 - len(t))
        tiempos = [t[0] + t[1], t[2], t[3], t[4], t[5] + t[6]]
        limites = b[1:5] if len(b) >= 5 else None
        fuente = "reloj"
    else:
        limites = zonas_api or [round(fc_max * p) for p in (0.6, 0.7, 0.8, 0.9)]
        tiempos = [0.0] * 5
        for i in range(len(s)):
            if s.hr[i] is None or not s.dt[i]:
                continue
            z = sum(1 for lim in limites if s.hr[i] > lim)
            tiempos[min(z, 4)] += s.dt[i]
        fuente = "calculadas"
    tot = sum(tiempos)
    if not tot:
        return None
    return {"pct": [round(x / tot * 100) for x in tiempos], "limites": limites, "fuente": fuente}


def _sobre(s: _Serie, techo: int) -> float | None:
    con = sobre = 0.0
    for i in range(len(s)):
        if s.hr[i] is None or not s.dt[i]:
            continue
        con += s.dt[i]
        if s.hr[i] > techo:
            sobre += s.dt[i]
    return sobre / con * 100 if con else None


def _vueltas(laps: list[dict], a_pie: bool) -> list[dict]:
    out = []
    for i, lap in enumerate(laps, 1):
        dist = num(lap.get("total_distance"))
        t = num(lap.get("total_timer_time")) or num(lap.get("total_elapsed_time"))
        cad = num(lap.get("avg_running_cadence"))
        if cad is None:
            cad = num(lap.get("avg_cadence"))
        if cad is not None:
            cad = (cad + (num(lap.get("avg_fractional_cadence")) or 0)) * (2 if a_pie else 1)
        out.append({"n": i, "dist": dist, "tiempo": t, "fc": num(lap.get("avg_heart_rate")),
                    "fc_max": num(lap.get("max_heart_rate")), "cad": cad,
                    "sube": num(lap.get("total_ascent")), "baja": num(lap.get("total_descent")),
                    "tipo": _s(lap.get("intensity")), "disparo": _s(lap.get("lap_trigger")),
                    "paso": lap.get("wkt_step_index")})
    return out


def _son_kms(vueltas: list[dict]) -> bool:
    if len(vueltas) < 2:
        return False
    cuerpo = vueltas[:-1]
    return all(v["dist"] and abs(v["dist"] - 1000) <= 20 and v["disparo"] in ("distance", "") for v in cuerpo)


def _series_fuerza(msgs: dict) -> list[dict]:
    por: dict[str, dict] = {}
    orden: list[str] = []
    for m in msgs.get("set_mesgs", []):
        if _s(m.get("set_type")) not in ("active", "1"):
            continue
        cat = _s(m.get("category")) or "otro"
        nombre = EJERCICIOS.get(cat, cat.replace("_", " "))
        e = por.setdefault(nombre, {"ejercicio": nombre, "series": 0, "reps": 0, "kg_max": None, "seg": 0.0})
        if nombre not in orden:
            orden.append(nombre)
        e["series"] += 1
        e["reps"] += int(num(m.get("repetitions")) or 0)
        e["seg"] += num(m.get("duration")) or 0.0
        w = num(m.get("weight"))
        if w:
            e["kg_max"] = max(w, e["kg_max"] or 0)
    return [por[n] for n in orden]


def analizar(fit_bytes: bytes, fc_max: int = 190, techo_suave: int = 145, zonas_api: list[int] | None = None) -> dict:
    msgs, errores = decodificar(fit_bytes)
    ses = (msgs.get("session_mesgs") or [{}])[0]
    deporte = _s(ses.get("sport")) or _s((msgs.get("sport_mesgs") or [{}])[0].get("sport"))
    a_pie = deporte in A_PIE
    recs = [r for r in msgs.get("record_mesgs", []) if isinstance(r.get("timestamp"), datetime)]
    t0 = recs[0]["timestamp"] if recs else (ses.get("start_time") if isinstance(ses.get("start_time"), datetime) else None)
    pausas = _pausas(msgs.get("event_mesgs", []), t0) if t0 else []
    serie = _Serie(recs, pausas, t0, a_pie) if recs else None

    disp = next((m for m in msgs.get("device_info_mesgs", []) if _s(m.get("device_index")) == "creator"), {})
    cad = num(ses.get("avg_running_cadence"))
    if cad is None:
        cad = num(ses.get("avg_cadence"))
    if cad is not None:
        cad = (cad + (num(ses.get("avg_fractional_cadence")) or 0)) * (2 if a_pie else 1)

    res: dict[str, Any] = {
        "deporte": deporte, "subdeporte": _s(ses.get("sub_sport")),
        "dispositivo": _s(disp.get("garmin_product")) or _s(disp.get("product_name")),
        "inicio_utc": t0.isoformat() if t0 else None,
        "distancia": num(ses.get("total_distance")),
        "tiempo": num(ses.get("total_timer_time")),
        "tiempo_total": num(ses.get("total_elapsed_time")),
        "fc": num(ses.get("avg_heart_rate")), "fc_max": num(ses.get("max_heart_rate")),
        "cadencia": cad,
        "zancada_m": (num(ses.get("avg_step_length")) or 0) / 1000 or None,
        "oscilacion_cm": (num(ses.get("avg_vertical_oscillation")) or 0) / 10 or None,
        "contacto_ms": num(ses.get("avg_stance_time")),
        "sube": num(ses.get("total_ascent")), "baja": num(ses.get("total_descent")),
        "te_aer": num(ses.get("total_training_effect")), "te_ana": num(ses.get("total_anaerobic_training_effect")),
        "carga": num(ses.get("training_load_peak")),
        "kcal": num(ses.get("total_calories")),
        "potencia": num(ses.get("avg_power")),
        "pausas": {"n": len(pausas), "seg": sum(b - a for a, b in pausas)},
        "errores_fit": [str(e) for e in errores][:3],
    }
    vueltas = _vueltas(msgs.get("lap_mesgs", []), a_pie)
    res["vueltas"] = vueltas
    res["vueltas_son_km"] = _son_kms(vueltas)
    if serie and len(serie) > 10:
        if res["fc"] is None:
            res["fc"] = serie.media(serie.hr, 0, len(serie))
            res["fc_max"] = serie.maximo(serie.hr, 0, len(serie))
        temps = [x for x in serie.temp if x is not None]
        res["temp"] = {"media": sum(temps) / len(temps), "min": min(temps)} if temps else None
        res["zonas"] = _zonas(msgs, serie, zonas_api, fc_max)
        res["sobre_techo_pct"] = _sobre(serie, techo_suave)
        if a_pie or deporte == "cycling":
            n, seg = _paradas_en_marcha(serie)
            res["parado_en_marcha"] = {"n": n, "seg": seg}
        if a_pie:
            res["deriva_pct"] = _deriva(serie)
            res["mejor_km"] = _mejor(serie, 1000)
            if not res["vueltas_son_km"]:
                res["parciales_km"] = _parciales_km(serie)
    res["fuerza"] = _series_fuerza(msgs)
    return res
