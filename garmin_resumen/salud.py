"""Extrae los datos diarios de salud de las respuestas de la API personal de Garmin.

Las formas exactas de las respuestas no están documentadas al detalle, así que cada
extractor busca varios nombres de campo posibles y tolera listas u objetos.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .util import a_fecha, as_list, num, pick


def _fecha(it: dict) -> str | None:
    d = a_fecha(pick(it, "calendarDate", "summaryDate", "date", "sleepDate", "startDate"))
    return d.isoformat() if d else None


def _poner(dias: dict, fecha: str | None, **vals: Any) -> None:
    if not fecha:
        return
    d = dias.setdefault(fecha, {})
    for k, v in vals.items():
        if v is not None:
            d[k] = v


def sueno(resp: Any, dias: dict) -> None:
    items = as_list(resp, "dailySleepSummaries", "sleepSummaries", "summaries", "data")
    if not items and isinstance(resp, dict) and isinstance(resp.get("dailySleepDTO"), dict):
        items = [resp]
    for it in items:
        dto = it.get("dailySleepDTO", it) if isinstance(it, dict) else {}
        seg = num(pick(dto, "sleepTimeSeconds", "totalSleepSeconds", "sleepTimeInSeconds", "durationInSeconds"))
        sc = pick(dto, "sleepScores")
        puntos = num(pick(sc, "value")) if isinstance(sc, dict) else None
        if puntos is None:
            puntos = num(pick(dto, "overallSleepScore", "sleepScore", "score"))
        _poner(dias, _fecha(dto) or _fecha(it),
               sueno_h=round(seg / 3600, 2) if seg else None,
               sueno_puntos=puntos,
               profundo_min=_min(pick(dto, "deepSleepSeconds")),
               rem_min=_min(pick(dto, "remSleepSeconds")),
               despierto_min=_min(pick(dto, "awakeSleepSeconds")),
               acostarse=_hora(pick(dto, "sleepStartTimestampLocal"), noche=True),
               levantarse=_hora(pick(dto, "sleepEndTimestampLocal")),
               resp_noche=num(pick(dto, "averageRespirationValue")),
               estres_noche=num(pick(dto, "avgSleepStress")),
               siesta_min=_min(pick(dto, "napTimeSeconds")) or None,
               sueno_necesario=round(num(pick(dto.get("sleepNeed") or {}, "actual")) / 60, 2)
               if isinstance(dto.get("sleepNeed"), dict) and seg and num(pick(dto["sleepNeed"], "actual")) else None,
               vfc_noche=num(pick(dto, "avgOvernightHrv")) or num(pick(it, "avgOvernightHrv")),
               fc_reposo=num(pick(dto, "restingHeartRate")) or num(pick(it, "restingHeartRate")))


def _hora(ms: Any, noche: bool = False) -> float | None:
    """Hora local decimal de un sello «Local» de Garmin (ms). De noche, las 23:30 son -0,5."""
    n = num(ms)
    if not n:
        return None
    t = datetime.fromtimestamp(n / 1000, tz=timezone.utc)
    h = t.hour + t.minute / 60
    return round(h - 24 if noche and h >= 12 else h, 2)


def _min(x: Any) -> int | None:
    n = num(x)
    return int(round(n / 60)) if n is not None else None


def resumenes(resp: Any, dias: dict) -> None:
    """Resúmenes diarios v2: movement.steps.value, heartRate.restingValue, stress.avgLevel, bodyBattery.*"""
    for it in as_list(resp, "data", "dailySummaries", "summaries"):
        if not isinstance(it, dict):
            continue
        mov = it.get("movement") if isinstance(it.get("movement"), dict) else {}
        st = mov.get("steps")
        pasos = num(st.get("value")) if isinstance(st, dict) else num(it.get("totalSteps"))
        hr = it.get("heartRate") if isinstance(it.get("heartRate"), dict) else {}
        fc_rep = num(hr.get("restingValue"))
        if fc_rep is None:
            fc_rep = num(it.get("restingHeartRate"))
        es = it.get("stress") if isinstance(it.get("stress"), dict) else {}
        estres = num(es.get("avgLevel"))
        if estres is None:
            estres = num(it.get("averageStressLevel"))
        if estres is not None and estres < 0:
            estres = None
        horas = None
        dur, sin = num(es.get("totalDurationInMillis")), num(es.get("uncategorizedProportion"))
        if dur and sin is not None:
            horas = round(dur * (1 - sin) / 3.6e6, 1)
        bb = it.get("bodyBattery") if isinstance(it.get("bodyBattery"), dict) else {}
        im = it.get("intensityMinutes") if isinstance(it.get("intensityMinutes"), dict) else {}
        mod, vig = num(im.get("moderate")), num(im.get("vigorous"))
        cal = it.get("calories") if isinstance(it.get("calories"), dict) else {}
        _poner(dias, _fecha(it),
               pasos=pasos if pasos else None,
               fc_reposo_dia=fc_rep,
               estres=estres,
               horas_reloj=horas,
               bb_max=num(bb.get("maxValue")) if bb.get("maxValue") is not None else num(it.get("bodyBatteryHighestValue")),
               bb_min=num(bb.get("minValue")) if bb.get("minValue") is not None else num(it.get("bodyBatteryLowestValue")),
               min_intensos=(mod or 0) + 2 * (vig or 0) if (mod or vig) else None,
               min_mod=mod or None, min_vig=vig or None,
               kcal_activas=num(cal.get("burnedActive")) or num(it.get("activeKilocalories")))


def _suma(a: Any, b: float) -> float | None:
    a = num(a)
    return None if a is None else a + b


def vfc(resp: Any, dias: dict) -> None:
    for it in as_list(resp, "hrvSummaries", "summaries", "data"):
        if not isinstance(it, dict):
            continue
        base = it.get("baseline") if isinstance(it.get("baseline"), dict) else {}
        lo, hi = num(base.get("balancedLow")), num(base.get("balancedUpper"))
        _poner(dias, _fecha(it),
               vfc_noche=num(pick(it, "lastNightAvg", "lastNightAverage")),
               vfc_semana=num(pick(it, "weeklyAvg", "weeklyAverage")),
               vfc_estado=pick(it, "status", "hrvStatus"),
               vfc_base=[lo, hi] if lo and hi else None)


def body_battery(resp: Any, dias: dict) -> None:
    for it in as_list(resp, "bodyBatteryReports", "reports", "data"):
        if not isinstance(it, dict):
            continue
        vals = []
        arr = it.get("bodyBatteryValuesArray") or it.get("bodyBatteryValues") or []
        for p in arr:
            if isinstance(p, (list, tuple)) and len(p) > 1 and num(p[1]) is not None:
                vals.append(num(p[1]))
            elif isinstance(p, dict) and num(pick(p, "value", "level")) is not None:
                vals.append(num(pick(p, "value", "level")))
        _poner(dias, _fecha(it),
               bb_max=max(vals) if vals else num(pick(it, "highest", "maxValue", "bodyBatteryHighestValue")),
               bb_min=min(vals) if vals else num(pick(it, "lowest", "minValue", "bodyBatteryLowestValue")),
               bb_carga=num(pick(it, "charged")), bb_gasto=num(pick(it, "drained")))


def vo2max(resp: Any, dias: dict) -> None:
    for it in as_list(resp, "data", "metrics", "maxMetrics"):
        if not isinstance(it, dict):
            continue
        g = it.get("generic") if isinstance(it.get("generic"), dict) else it
        v = num(pick(g, "vo2MaxPreciseValue", "vo2MaxValue", "vo2Max"))
        _poner(dias, _fecha(g) or _fecha(it), vo2max=round(v, 1) if v else None)


def peso(resp: Any, dias: dict) -> None:
    items = as_list(resp, "dateWeightList", "dailyWeightSummaries", "weights", "data")
    for it in items:
        if not isinstance(it, dict):
            continue
        src = it.get("latestWeight") if isinstance(it.get("latestWeight"), dict) else it
        w = num(pick(src, "weight", "weightInGrams"))
        if w and w > 300:
            w /= 1000
        _poner(dias, _fecha(src) or _fecha(it), peso_kg=round(w, 1) if w else None,
               grasa_pct=num(pick(src, "bodyFat", "bodyFatPercentage")))


def zonas_carrera(resp: Any) -> dict | None:
    """Límites de zonas de FC que tiene configurados en Garmin (carrera, o los generales)."""
    items = [x for x in as_list(resp, "zones", "heartRateZones", "data") if isinstance(x, dict)]
    if isinstance(resp, dict) and not items and "zone1Floor" in str(resp):
        items = [resp]
    elegido = None
    for it in items:
        dep = str(pick(it, "sport", "sportType") or "").upper()
        if dep in ("RUNNING", "RUN"):
            elegido = it
            break
        if dep in ("DEFAULT", "", "GENERIC") and elegido is None:
            elegido = it
    if not elegido:
        return None
    pisos = [num(pick(elegido, f"zone{i}Floor")) for i in range(1, 6)]
    if any(p is None for p in pisos):
        return None
    return {"limites": [int(p) for p in pisos[1:]], "z1_desde": int(pisos[0]),
            "fc_max": num(pick(elegido, "maxHeartRateUsed")),
            "umbral": num(pick(elegido, "lactateThresholdHeartRateUsed")),
            "metodo": pick(elegido, "trainingMethod")}


def edad_fisica(resp: Any, dias: dict, fecha: str) -> None:
    """Edad física de Garmin y la que podría alcanzar."""
    if isinstance(resp, dict):
        ef, ep = num(resp.get("fitnessAge")), num(resp.get("achievableFitnessAge"))
        _poner(dias, fecha, edad_fisica=round(ef, 1) if ef else None, edad_posible=round(ep, 1) if ep else None)


def spo2(resp: Any, dias: dict, fecha: str) -> None:
    if isinstance(resp, dict):
        _poner(dias, fecha, spo2=num(resp.get("avgSleepSpO2")) or num(resp.get("averageSpO2")))
