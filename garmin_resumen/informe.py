"""Textos en Markdown: ficha de cada actividad y el resumen corto (ULTIMO.md)."""
from __future__ import annotations

from datetime import date, timedelta
from statistics import mean

from .util import (a_fecha, f_fecha, f_fecha_larga, f_km, f_miles, f_num, f_ritmo, f_tiempo, lunes)

TIPOS = {
    "running": "Carrera", "trail_running": "Trail", "treadmill_running": "Cinta", "track_running": "Pista",
    "indoor_running": "Carrera en interior", "virtual_run": "Carrera virtual", "street_running": "Carrera",
    "obstacle_run": "Carrera de obstáculos", "ultra_run": "Ultra", "walking": "Caminata", "hiking": "Senderismo",
    "casual_walking": "Paseo", "speed_walking": "Marcha", "cycling": "Bici", "road_biking": "Bici de carretera",
    "mountain_biking": "BTT", "indoor_cycling": "Bici estática", "virtual_ride": "Bici virtual", "gravel_cycling": "Gravel",
    "e_bike_fitness": "Bici eléctrica", "strength_training": "Fuerza", "hiit": "HIIT", "cardio": "Cardio",
    "indoor_cardio": "Cardio", "yoga": "Yoga", "pilates": "Pilates", "mobility": "Movilidad", "breathwork": "Respiración",
    "lap_swimming": "Natación en piscina", "open_water_swimming": "Aguas abiertas", "swimming": "Natación",
    "padel": "Pádel", "tennis": "Tenis", "elliptical": "Elíptica", "stair_climbing": "Escaleras",
    "indoor_rowing": "Remo ergómetro", "rowing": "Remo", "other": "Otra", "multi_sport": "Multideporte",
}
SENSACION = {0: "muy floja", 25: "floja", 50: "normal", 75: "fuerte", 100: "muy fuerte"}
ESTADO_VFC = {"BALANCED": "equilibrada", "UNBALANCED": "desequilibrada", "LOW": "baja", "POOR": "muy baja",
              "NONE": "sin línea base"}


def es_carrera(tipo: str) -> bool:
    return "run" in (tipo or "")


def es_fuerza(tipo: str) -> bool:
    return tipo in ("strength_training", "hiit", "cardio", "indoor_cardio", "pilates", "yoga", "mobility")


def es_bici(tipo: str) -> bool:
    return any(x in (tipo or "") for x in ("cycling", "biking", "ride", "bike"))


def tipo_es(tipo: str) -> str:
    return TIPOS.get(tipo, (tipo or "otra").replace("_", " ").capitalize())


def con_distancia(tipo: str) -> bool:
    return es_carrera(tipo) or es_bici(tipo) or any(x in (tipo or "") for x in ("walk", "hik", "swim", "row", "ski"))


def _mayus(s: str) -> str:
    return s[:1].upper() + s[1:]


def _ritmo_o_vel(act: dict) -> str:
    d, t = act.get("dist"), act.get("tiempo")
    if not d or not t or d < 50 or not con_distancia(act.get("tipo")):
        return "–"
    if es_bici(act["tipo"]):
        return f"{f_num(d / t * 3.6)} km/h"
    return f"{f_ritmo(t / d * 1000)}/km"


def ficha(act: dict) -> str:
    f = act.get("fit") or {}
    fecha = a_fecha(act["inicio_local"])
    hora = act["inicio_local"][11:16]
    L = [f"# {tipo_es(act['tipo'])} · {f_fecha_larga(fecha)}, {hora} · «{act.get('nombre') or 'sin título'}»", ""]
    extra = []
    if act.get("entreno"):
        extra.append(f"Entreno del reloj: {act['entreno']}")
    if act.get("descripcion"):
        extra.append(f"Notas: {act['descripcion']}")
    if extra:
        L += [" · ".join(extra), ""]
    linea = []
    if act.get("dist") and act["dist"] > 50 and con_distancia(act["tipo"]):
        linea.append(f"Distancia **{f_km(act['dist'])} km**")
    t = f"tiempo **{f_tiempo(act.get('tiempo'))}**"
    det = []
    if act.get("tiempo_mov") and act.get("tiempo") and act["tiempo"] - act["tiempo_mov"] > 20:
        det.append(f"en movimiento {f_tiempo(act['tiempo_mov'])}")
    if act.get("tiempo_total") and act.get("tiempo") and act["tiempo_total"] - act["tiempo"] > 20:
        det.append(f"total con pausas {f_tiempo(act['tiempo_total'])}")
    linea.append(t + (f" ({'; '.join(det)})" if det else ""))
    rv = _ritmo_o_vel(act)
    if rv != "–":
        linea.append(("velocidad " if es_bici(act["tipo"]) else "ritmo ") + f"**{rv}**")
    if act.get("gap") and act.get("dist") and act.get("tiempo") and es_carrera(act["tipo"]):
        ritmo, gap = act["tiempo"] / act["dist"] * 1000, 1000 / act["gap"]
        if abs(ritmo - gap) >= 5:
            linea.append(f"ajustado a la pendiente {f_ritmo(gap)}/km")
    L.append("- " + _mayus(" · ".join(linea)))
    fc = []
    if act.get("fc"):
        fc.append(f"FC media {f_num(act['fc'], 0)} · máx {f_num(act.get('fc_max'), 0)}")
    if f.get("sobre_techo_pct") is not None and act.get("techo"):
        fc.append(f"por encima de {act['techo']}: {f_num(f['sobre_techo_pct'], 0)} % del tiempo")
    if fc:
        L.append("- " + " · ".join(fc))
    z = f.get("zonas")
    if z:
        lim = "/".join(str(x) for x in z["limites"]) if z.get("limites") else "?"
        L.append(f"- Zonas FC ({'del reloj' if z['fuente'] == 'reloj' else 'calculadas'}; cortes {lim}): "
                 + " · ".join(f"Z{i + 1} {p} %" for i, p in enumerate(z["pct"])))
    mec = []
    if act.get("cad"):
        mec.append(f"cadencia {f_num(act['cad'], 0)} ppm")
    if f.get("zancada_m"):
        mec.append(f"zancada {f_num(f['zancada_m'], 2)} m")
    if f.get("oscilacion_cm"):
        mec.append(f"oscilación {f_num(f['oscilacion_cm'])} cm")
    if f.get("contacto_ms"):
        mec.append(f"contacto {f_num(f['contacto_ms'], 0)} ms")
    if act.get("sube") is not None:
        mec.append(f"desnivel +{f_num(act['sube'], 0)}/−{f_num(act.get('baja'), 0)} m")
    if f.get("temp"):
        mec.append(f"temp. del reloj {f_num(f['temp']['media'], 0)} °C")
    if mec and con_distancia(act["tipo"]):
        L.append("- " + _mayus(" · ".join(mec)))
    ef = []
    if act.get("te_aer") is not None:
        ef.append(f"Training Effect {f_num(act['te_aer'])} aeróbico / {f_num(act.get('te_ana'))} anaeróbico"
                  + (f" ({act['te_etiqueta']})" if act.get("te_etiqueta") else ""))
    if act.get("carga"):
        ef.append(f"carga {f_num(act['carga'], 0)}")
    if act.get("rpe"):
        ef.append(f"RPE {f_num(act['rpe'], 0)}/10")
    if act.get("sensacion"):
        ef.append(f"sensación {act['sensacion']}")
    if act.get("vo2max"):
        ef.append(f"VO2máx {f_num(act['vo2max'], 0)}")
    if ef:
        L.append("- " + " · ".join(ef))
    if f.get("deriva_pct") is not None:
        L.append(f"- Deriva ritmo:FC {f_num(f['deriva_pct'])} % (solo vale en rodajes continuos; por debajo de 5 % = buen fondo)")
    pa = []
    if f.get("pausas", {}).get("n"):
        pa.append(f"pausas del reloj: {f['pausas']['n']} ({f_tiempo(f['pausas']['seg'])})")
    if f.get("parado_en_marcha", {}).get("n"):
        pa.append(f"parado con el reloj en marcha: {f['parado_en_marcha']['n']} ({f_tiempo(f['parado_en_marcha']['seg'])})")
    if pa:
        L.append("- " + _mayus(" · ".join(pa)))
    if f.get("mejor_km"):
        L.append(f"- Mejor km: {f_ritmo(f['mejor_km']['tiempo'])} (desde el km {f_num(f['mejor_km']['desde_km'])})")

    vueltas = f.get("vueltas") or []
    vueltas = [v for v in vueltas if (v.get("dist") or 0) >= 50 or (v.get("tiempo") or 0) >= 20]
    if vueltas and f.get("vueltas_son_km"):
        L += ["", "Parciales por km (vueltas de Garmin):", "",
              "| Km | Ritmo | FC | Máx | Cad | Desnivel |", "|---|---|---|---|---|---|"]
        for v in vueltas:
            L.append(f"| {f_num((v['dist'] or 0) / 1000, 2) if v is vueltas[-1] and abs((v['dist'] or 0) - 1000) > 20 else v['n']} | "
                     f"{f_ritmo(v['tiempo'] / v['dist'] * 1000 if v['dist'] and v['tiempo'] else None)} | "
                     f"{f_num(v['fc'], 0)} | {f_num(v['fc_max'], 0)} | {f_num(v['cad'], 0)} | "
                     f"+{f_num(v['sube'], 0)}/−{f_num(v['baja'], 0)} |")
    elif len(vueltas) > 1:
        L += ["", "Vueltas (las de Garmin):", "",
              "| # | Tipo | Dist. | Tiempo | Ritmo | FC | Máx | Cad |", "|---|---|---|---|---|---|---|---|"]
        for v in vueltas:
            ritmo = f_ritmo(v["tiempo"] / v["dist"] * 1000) if v["dist"] and v["tiempo"] and v["dist"] > 50 else "–"
            L.append(f"| {v['n']} | {_tipo_vuelta(v['tipo'])} | {f_km(v['dist'])} | {f_tiempo(v['tiempo'])} | {ritmo} | "
                     f"{f_num(v['fc'], 0)} | {f_num(v['fc_max'], 0)} | {f_num(v['cad'], 0)} |")
    pk = f.get("parciales_km") or []
    if pk and not f.get("vueltas_son_km") and len(pk) > 1:
        L += ["", "Por km (calculado del FIT; forma de la sesión, no sustituye a las vueltas):", "",
              "| Km | Ritmo | FC | Máx | Cad | Desnivel |", "|---|---|---|---|---|---|"]
        for p in pk:
            km = f_num(p["km"], 2) if p.get("parcial") else str(p["km"])
            L.append(f"| {km} | {f_ritmo(p['tiempo'] / p['dist'] * 1000)} | {f_num(p['fc'], 0)} | {f_num(p['fc_max'], 0)} | "
                     f"{f_num(p['cad'], 0)} | +{f_num(p['sube'], 0)}/−{f_num(p['baja'], 0)} |")
    fz = f.get("fuerza") or act.get("fuerza_garmin") or []
    if fz:
        L += ["", "Fuerza (lo que registró el reloj):", "", "| Ejercicio | Series | Reps | Kg máx |", "|---|---|---|---|"]
        for e in fz:
            L.append(f"| {e['ejercicio']} | {e['series']} | {e['reps'] or '–'} | {f_num(e.get('kg_max'))} |")
    L += ["", f"Garmin id {act['id']}" + (f" · {f['dispositivo']}" if f.get("dispositivo") else "")
          + (f" · FIT: {act['archivo_fit']}" if act.get("archivo_fit") else "")]
    return "\n".join(L) + "\n"


def _tipo_vuelta(t: str) -> str:
    return {"active": "activo", "rest": "recuperación", "warmup": "calentamiento", "cooldown": "vuelta a la calma",
            "recovery": "recuperación", "interval": "serie"}.get(t, t or "–")


def fc_reposo(s: dict) -> float | None:
    """FC en reposo fiable: la de la noche, o la del día si llevó el reloj al menos 16 h."""
    if s.get("fc_reposo") is not None:
        return s["fc_reposo"]
    if s.get("fc_reposo_dia") is not None and ((s.get("horas_reloj") or 0) >= 16 or s.get("sueno_h")):
        return s["fc_reposo_dia"]
    return None


def _media(vals: list) -> float | None:
    vals = [v for v in vals if v is not None]
    return mean(vals) if vals else None


def ultimo(acts: list[dict], salud: dict, hoy: date, generado: str, avisos: list[str], zonas: dict | None,
           dias: int = 14, semanas: int = 8) -> str:
    L = [f"# Garmin · actualizado {generado} (hora local)", "",
         "Fuente: API personal oficial de Garmin. Distancias, tiempos y ritmos son los de Garmin Connect.", ""]
    if avisos:
        L += ["## Avisos", ""] + [f"- {a}" for a in avisos] + [""]

    desde = hoy - timedelta(days=dias - 1)
    recientes = [a for a in acts if a_fecha(a["inicio_local"]) >= desde]
    L += [f"## Actividades (últimos {dias} días)", ""]
    if recientes:
        L += ["| Día | Hora | Actividad | Km | Tiempo | Ritmo | FC med/máx | Carga | TE | Ficha |", "|---|---|---|---|---|---|---|---|---|---|"]
        for a in sorted(recientes, key=lambda a: a["inicio_local"], reverse=True):
            d = a_fecha(a["inicio_local"])
            L.append(f"| {f_fecha(d)} | {a['inicio_local'][11:16]} | {tipo_es(a['tipo'])}: {(a.get('nombre') or '')[:28]} | "
                     f"{f_km(a.get('dist')) if a.get('dist') and a['dist'] > 50 and con_distancia(a['tipo']) else '–'} | {f_tiempo(a.get('tiempo'))} | "
                     f"{_ritmo_o_vel(a)} | {f_num(a.get('fc'), 0)}/{f_num(a.get('fc_max'), 0)} | {f_num(a.get('carga'), 0)} | "
                     f"{f_num(a.get('te_aer'))}/{f_num(a.get('te_ana'))} | {a['archivo_md']} |")
    else:
        L.append("Sin actividades en estos días.")
    L.append("")

    L += ["## Semanas (lunes a domingo)", "",
          "| Semana | Km carrera | Salidas | Más larga | Otras sesiones | Horas | Carga |", "|---|---|---|---|---|---|---|"]
    lun = lunes(hoy)
    for k in range(semanas):
        a0 = lun - timedelta(weeks=k)
        a1 = a0 + timedelta(days=6)
        sem = [a for a in acts if a0 <= a_fecha(a["inicio_local"]) <= a1]
        car = [a for a in sem if es_carrera(a["tipo"])]
        otras = {}
        for a in sem:
            if not es_carrera(a["tipo"]):
                otras[tipo_es(a["tipo"])] = otras.get(tipo_es(a["tipo"]), 0) + 1
        km = sum((a.get("dist") or 0) for a in car) / 1000
        larga = max(((a.get("dist") or 0) for a in car), default=0) / 1000
        horas = sum((a.get("tiempo") or 0) for a in sem) / 3600
        carga = sum((a.get("carga") or 0) for a in sem)
        L.append(f"| {a0.day} {f_fecha(a0).split()[2]} – {a1.day} {f_fecha(a1).split()[2]} | {f_num(km)} | {len(car)} | "
                 f"{f_num(larga)} | {', '.join(f'{v} {k.lower()}' for k, v in otras.items()) or '–'} | {f_num(horas)} | {f_num(carga, 0)} |")
    L.append("")

    L += [f"## Salud (últimos {dias} días)", "",
          "| Día | Reloj puesto | Sueño | Puntos | VFC noche | FC reposo | Body Battery máx/mín | Estrés | Pasos |", "|---|---|---|---|---|---|---|---|---|"]
    for k in range(dias):
        d = hoy - timedelta(days=k)
        s = salud.get(d.isoformat(), {})
        if not s:
            continue
        vfc = f_num(s.get("vfc_noche"), 0)
        if s.get("vfc_estado"):
            vfc += f" ({ESTADO_VFC.get(str(s['vfc_estado']).upper(), str(s['vfc_estado']).lower())})"
        fr = fc_reposo(s)
        frt = f_num(fr, 0) if fr is not None else (f"({f_num(s['fc_reposo_dia'], 0)})" if s.get("fc_reposo_dia") else "–")
        L.append(f"| {f_fecha(d)} | {f_num(s.get('horas_reloj'))} h | {f_tiempo(s['sueno_h'] * 3600)[:-3] if s.get('sueno_h') else '–'} | "
                 f"{f_num(s.get('sueno_puntos'), 0)} | {vfc} | {frt} | {f_num(s.get('bb_max'), 0)}/{f_num(s.get('bb_min'), 0)} | "
                 f"{f_num(s.get('estres'), 0)} | {f_miles(s.get('pasos'))} |")
    L += ["", "FC en reposo entre paréntesis: ese día no se durmió con el reloj y no es fiable. Sueño, VFC y FC en reposo solo salen si se duerme con el reloj.", ""]
    L.append("")

    L += ["## Tendencias", ""]
    L += tendencias(acts, salud, hoy, zonas)
    return "\n".join(L) + "\n"


def tendencias(acts: list[dict], salud: dict, hoy: date, zonas: dict | None) -> list[str]:
    out = []

    def ventana(n, clave, fin=hoy):
        return [salud.get((fin - timedelta(days=i)).isoformat(), {}).get(clave) for i in range(n)]

    v7, v28 = _media(ventana(7, "vfc_noche")), _media(ventana(28, "vfc_noche"))
    base = next((salud[d]["vfc_base"] for d in sorted(salud, reverse=True) if salud[d].get("vfc_base")), None)
    if v7:
        out.append(f"- VFC nocturna: media 7 días {f_num(v7, 0)} ms; 28 días {f_num(v28, 0)} ms"
                   + (f"; línea base de Garmin {f_num(base[0], 0)}-{f_num(base[1], 0)}" if base else "") + ".")
    def fcr(n):
        return [fc_reposo(salud.get((hoy - timedelta(days=i)).isoformat(), {})) for i in range(n)]

    r7, r28 = _media(fcr(7)), _media(fcr(28))
    if r7:
        out.append(f"- FC en reposo: media 7 días {f_num(r7, 0)}; 28 días {f_num(r28, 0)}.")
    s7 = _media(ventana(7, "sueno_h"))
    if s7:
        out.append(f"- Sueño: media 7 días {f_tiempo(s7 * 3600)[:-3]} h; puntuación media {f_num(_media(ventana(7, 'sueno_puntos')), 0)}.")
    vo2 = [(d, salud[d]["vo2max"]) for d in sorted(salud) if salud[d].get("vo2max")]
    if vo2:
        ult = vo2[-1]
        hace = [v for d, v in vo2 if d <= (hoy - timedelta(days=30)).isoformat()]
        out.append(f"- VO2máx (Garmin): {f_num(ult[1])} el {f_fecha(a_fecha(ult[0]))}" + (f"; hace 30 días {f_num(hace[-1])}" if hace else "") + ".")
    pesos = [(d, salud[d]["peso_kg"]) for d in sorted(salud) if salud[d].get("peso_kg")]
    if pesos:
        out.append(f"- Peso: {f_num(pesos[-1][1])} kg el {f_fecha(a_fecha(pesos[-1][0]))}.")

    def carga_entre(a, b):
        return sum((x.get("carga") or 0) for x in acts if a <= a_fecha(x["inicio_local"]) <= b)

    def km_entre(a, b):
        return sum((x.get("dist") or 0) for x in acts if es_carrera(x["tipo"]) and a <= a_fecha(x["inicio_local"]) <= b) / 1000

    c7 = carga_entre(hoy - timedelta(days=6), hoy)
    c28 = carga_entre(hoy - timedelta(days=27), hoy) / 4
    if c28:
        out.append(f"- Carga de 7 días {f_num(c7, 0)} frente a la media semanal de 28 días {f_num(c28, 0)}: ratio {f_num(c7 / c28, 2)}.")
    k7, k28 = km_entre(hoy - timedelta(days=6), hoy), km_entre(hoy - timedelta(days=27), hoy) / 4
    out.append(f"- Km de carrera: últimos 7 días {f_num(k7)}; media semanal de 28 días {f_num(k28)}.")
    if zonas:
        out.append(f"- Zonas de FC de carrera en Garmin ({zonas.get('metodo') or 'método ?'}): Z1 desde {zonas['z1_desde']}, "
                   f"cortes {'/'.join(str(x) for x in zonas['limites'])}" + (f", FC máx {f_num(zonas['fc_max'], 0)}" if zonas.get("fc_max") else "") + ".")
    return out


def avisos_salud(acts: list[dict], salud: dict, hoy: date) -> list[str]:
    out = []
    ayer, hoy_s = salud.get((hoy - timedelta(days=1)).isoformat(), {}), salud.get(hoy.isoformat(), {})
    ult = hoy_s or ayer
    est = str(ult.get("vfc_estado") or "").upper()
    if est in ("LOW", "POOR", "UNBALANCED"):
        out.append(f"VFC {ESTADO_VFC.get(est, est.lower())} según Garmin: ojo con la intensidad hoy.")
    r7 = _media([fc_reposo(salud.get((hoy - timedelta(days=i)).isoformat(), {})) for i in range(3)])
    r28 = _media([fc_reposo(salud.get((hoy - timedelta(days=i)).isoformat(), {})) for i in range(3, 31)])
    if r7 and r28 and r7 - r28 >= 5:
        out.append(f"FC en reposo de los últimos 3 días ({f_num(r7, 0)}) 5 o más pulsaciones por encima de lo normal ({f_num(r28, 0)}): posible fatiga, mal sueño o algo que se está incubando.")
    cortas = [salud.get((hoy - timedelta(days=i)).isoformat(), {}).get("sueno_h") for i in range(2)]
    if all(c is not None and c < 6 for c in cortas):
        out.append("Dos noches seguidas por debajo de 6 h de sueño.")
    c7 = sum((x.get("carga") or 0) for x in acts if a_fecha(x["inicio_local"]) > hoy - timedelta(days=7))
    c28 = sum((x.get("carga") or 0) for x in acts if a_fecha(x["inicio_local"]) > hoy - timedelta(days=28)) / 4
    if c28 >= 100 and c7 / c28 > 1.5:
        out.append(f"Carga de la última semana {f_num(c7 / c28, 2)} veces tu media: pico de carga, riesgo de lesión si se repite.")
    return out


def historia_dias(acts: list[dict], salud: dict, hoy: date, n: int, carga_dia: dict, km_dia: dict) -> dict:
    """Series diarias compactas (la más antigua primero) para las tendencias de la app."""
    fuerza: dict[str, int] = {}
    for a in acts:
        if es_fuerza(a["tipo"]):
            f = a["inicio_local"][:10]
            fuerza[f] = fuerza.get(f, 0) + 1
    ini = hoy - timedelta(days=n - 1)
    campos = {"sueno": ("sueno_h", 2), "sp": ("sueno_puntos", 0), "vfc": ("vfc_noche", 0), "pasos": ("pasos", 0), "min": ("min_intensos", 0),
              "estres": ("estres", 0), "bb": ("bb_max", 0), "peso": ("peso_kg", 1), "vo2": ("vo2max", 1), "resp": ("resp_noche", 1),
              "acost": ("acostarse", 2), "lev": ("levantarse", 2), "reloj": ("horas_reloj", 0), "ef": ("edad_fisica", 1)}
    out: dict[str, list] = {k: [] for k in [*campos, "fcr", "km", "carga", "fuerza"]}

    def red(v, d):
        return None if v is None else (int(round(v)) if d == 0 else round(v, d))

    for k in range(n):
        f = (ini + timedelta(days=k)).isoformat()
        s = salud.get(f, {})
        for c, (clave, d) in campos.items():
            out[c].append(red(s.get(clave), d))
        out["fcr"].append(red(fc_reposo(s), 0))
        out["km"].append(red(km_dia.get(f), 1))
        out["carga"].append(red(carga_dia.get(f), 0))
        out["fuerza"].append(fuerza.get(f))
    return {"ini": ini.isoformat(), "n": n, "c": {k: v for k, v in out.items() if any(x is not None for x in v)}}


def meses_json(acts: list[dict], salud: dict, hoy: date, n: int = 13) -> list[dict]:
    """Totales y medias por mes, el más reciente primero."""
    out = []
    y, m = hoy.year, hoy.month
    for _ in range(n):
        ym = f"{y}-{m:02d}"
        sa = [a for a in acts if a["inicio_local"][:7] == ym]
        ds = [v for f, v in salud.items() if f[:7] == ym]

        def med(vals, d=1):
            vals = [v for v in vals if v is not None]
            return round(mean(vals), d) if vals else None

        km = sum((a.get("dist") or 0) for a in sa if es_carrera(a["tipo"])) / 1000
        fila = {"m": ym, "km": round(km, 1), "h": round(sum((a.get("tiempo") or 0) for a in sa) / 3600, 1), "ses": len(sa),
                "sueno": med([x.get("sueno_h") for x in ds], 2), "noches": sum(1 for x in ds if x.get("sueno_h")),
                "noches7": sum(1 for x in ds if (x.get("sueno_h") or 0) >= 7), "fcr": med([fc_reposo(x) for x in ds], 0),
                "vfc": med([x.get("vfc_noche") for x in ds], 0), "pasos": med([x.get("pasos") for x in ds if (x.get("horas_reloj") or 0) >= 7], 0),
                "min": round(sum(x.get("min_intensos") or 0 for x in ds))}
        if sa or ds:
            out.append(fila)
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out


def app_json(acts: list[dict], salud: dict, hoy: date, generado: str, avisos: list[str], zonas: dict | None,
             dias: int = 14, semanas: int = 8, historia: int = 180, marcas: list | None = None) -> dict:
    """Datos compactos para una app o una revisión diaria con un asistente de IA."""
    def r(x, n=1):
        return None if x is None else round(x, n)

    carga_dia: dict[str, float] = {}
    km_dia: dict[str, float] = {}
    for a in acts:
        f = a["inicio_local"][:10]
        carga_dia[f] = carga_dia.get(f, 0) + (a.get("carga") or 0)
        if es_carrera(a["tipo"]):
            km_dia[f] = km_dia.get(f, 0) + (a.get("dist") or 0) / 1000
    filas = []
    for k in range(dias):
        d = (hoy - timedelta(days=k)).isoformat()
        s = salud.get(d, {})
        fr = fc_reposo(s)
        filas.append({"f": d, "reloj": s.get("horas_reloj"), "sueno": r(s.get("sueno_h"), 2), "sp": s.get("sueno_puntos"),
                      "prof": s.get("profundo_min"), "rem": s.get("rem_min"), "desp": s.get("despierto_min"),
                      "vfc": s.get("vfc_noche"), "vfc_e": s.get("vfc_estado"),
                      "fcr": fr if fr is not None else s.get("fc_reposo_dia"), "fcr_ok": fr is not None,
                      "bbmax": s.get("bb_max"), "bbmin": s.get("bb_min"), "estres": s.get("estres"), "pasos": s.get("pasos"),
                      "carga": r(carga_dia.get(d), 0), "km": r(km_dia.get(d), 2), "min": s.get("min_intensos"),
                      "resp": s.get("resp_noche"), "acost": s.get("acostarse"), "lev": s.get("levantarse")})

    def media(clave, n, fn=None):
        vals = []
        for k in range(n):
            s = salud.get((hoy - timedelta(days=k)).isoformat(), {})
            v = fn(s) if fn else s.get(clave)
            if v is not None:
                vals.append(v)
        return r(mean(vals), 1) if vals else None

    base = next((salud[d]["vfc_base"] for d in sorted(salud, reverse=True) if salud[d].get("vfc_base")), None)
    desde = hoy - timedelta(days=dias - 1)
    ult = []
    for a in sorted(acts, key=lambda a: a["inicio_local"], reverse=True):
        if a_fecha(a["inicio_local"]) < desde:
            break
        ritmo = None
        if a.get("dist") and a.get("tiempo") and con_distancia(a["tipo"]) and not es_bici(a["tipo"]):
            ritmo = f_ritmo(a["tiempo"] / a["dist"] * 1000)
        ult.append({"f": a["inicio_local"][:10], "h": a["inicio_local"][11:16], "id": a["id"], "tipo": tipo_es(a["tipo"]),
                    "carrera": es_carrera(a["tipo"]), "nombre": a.get("nombre"),
                    "km": r((a.get("dist") or 0) / 1000, 2) if con_distancia(a["tipo"]) and a.get("dist") else None,
                    "t": f_tiempo(a.get("tiempo")), "ritmo": ritmo, "fc": r(a.get("fc"), 0), "fcmax": r(a.get("fc_max"), 0),
                    "carga": r(a.get("carga"), 0), "te": [r(a.get("te_aer")), r(a.get("te_ana"))], "ficha": a.get("archivo_md")})
    sem = []
    lun = lunes(hoy)
    for k in range(semanas):
        a0 = lun - timedelta(weeks=k)
        a1 = a0 + timedelta(days=6)
        sa = [a for a in acts if a0 <= a_fecha(a["inicio_local"]) <= a1]
        car = [a for a in sa if es_carrera(a["tipo"])]
        sem.append({"ini": a0.isoformat(), "km": r(sum((a.get("dist") or 0) for a in car) / 1000, 1), "n": len(car),
                    "larga": r(max(((a.get("dist") or 0) for a in car), default=0) / 1000, 1),
                    "otras": len(sa) - len(car), "h": r(sum((a.get("tiempo") or 0) for a in sa) / 3600, 1),
                    "carga": r(sum((a.get("carga") or 0) for a in sa), 0)})
    c7 = sum(v for f, v in carga_dia.items() if hoy - timedelta(days=6) <= date.fromisoformat(f) <= hoy)
    c28 = sum(v for f, v in carga_dia.items() if hoy - timedelta(days=27) <= date.fromisoformat(f) <= hoy) / 4
    k7 = sum(v for f, v in km_dia.items() if hoy - timedelta(days=6) <= date.fromisoformat(f) <= hoy)
    k28 = sum(v for f, v in km_dia.items() if hoy - timedelta(days=27) <= date.fromisoformat(f) <= hoy) / 4
    vo2 = [(d, salud[d]["vo2max"]) for d in sorted(salud) if salud[d].get("vo2max")]
    hace = [v for d, v in vo2 if d <= (hoy - timedelta(days=30)).isoformat()]
    pesos = [(d, salud[d]["peso_kg"]) for d in sorted(salud) if salud[d].get("peso_kg")]
    return {"v": 1, "generado": generado, "hoy": hoy.isoformat(), "avisos": avisos, "dias": filas,
            "medias": {"vfc7": media("vfc_noche", 7), "vfc28": media("vfc_noche", 28), "vfc_base": base,
                       "fcr7": media(None, 7, fc_reposo), "fcr28": media(None, 28, fc_reposo),
                       "sueno7": media("sueno_h", 7), "sp7": media("sueno_puntos", 7), "noches7": sum(
                           1 for k in range(7) if salud.get((hoy - timedelta(days=k)).isoformat(), {}).get("sueno_h"))},
            "acts": ult, "semanas": sem,
            "carga": {"c7": r(c7, 0), "c28": r(c28, 0), "ratio": r(c7 / c28, 2) if c28 else None},
            "km": {"k7": r(k7, 1), "k28": r(k28, 1)},
            "vo2": {"v": vo2[-1][1], "f": vo2[-1][0], "hace30": hace[-1] if hace else None} if vo2 else None,
            "peso": {"kg": pesos[-1][1], "f": pesos[-1][0]} if pesos else None,
            "edad": next(({"v": salud[d]["edad_fisica"], "pos": salud[d].get("edad_posible"), "f": d}
                          for d in sorted(salud, reverse=True) if salud[d].get("edad_fisica")), None),
            "marcas": marcas or [], "meses": meses_json(acts, salud, hoy),
            # al menos 180 días y siempre desde diciembre de 2026, para el calendario del año
            "hist": historia_dias(acts, salud, hoy, min(400, max(historia, (hoy - date(2026, 12, 1)).days + 1)), carga_dia, km_dia),
            "zonas": zonas}
