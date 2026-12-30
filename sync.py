#!/usr/bin/env python3
"""Descarga datos propios de Garmin (API personal oficial) y los deja resumidos en local.

Se lanza a mano con `python sync.py`. Escribe:
  resumen/ULTIMO.md               resumen corto de las últimas dos semanas
  resumen/actividades/AAAA/*.md   una ficha por actividad
  datos/actividades.json          índice de todas las actividades
  datos/actividades/AAAA/<id>.json  datos completos de cada actividad (Garmin + análisis del FIT)
  datos/fit/AAAA/*.zip            archivo original del reloj
  datos/salud/AAAA-MM.json        sueño, VFC, FC en reposo, Body Battery, estrés, pasos, VO2máx y peso por día
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
import time
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable

from garmin_personal_api.auth import PersonalApiAuthenticator
from garmin_personal_api.client import GarminPersonalApiClient
from garmin_personal_api.errors import HttpError

from garmin_resumen import fit as fitmod
from garmin_resumen import informe
from garmin_resumen import salud as saludmod
from garmin_resumen import trazos
from garmin_resumen.util import a_fecha, ahora_madrid, as_list, f_fecha_larga, lunes, num, rango

RAIZ = Path(__file__).resolve().parent
_DEFECTO = {"fc_max": 190, "techo_suave": 145, "dias_primera_vez": 120, "dias_normal": 21,
             "dias_refrescar_detalle": 14, "dias_resumen": 14, "semanas_resumen": 8,
             "dias_historia": 180, "descargar_fit": True, "excluir": {}, "correcciones": {}}
try:
    CONF = {**_DEFECTO, **json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))}
except (FileNotFoundError, ValueError):
    CONF = dict(_DEFECTO)
EXCLUIR = CONF.get("excluir", {})  # actividades a excluir por ID, si las hay
DATOS, RESUMEN = RAIZ / "datos", RAIZ / "resumen"
ESTADO = DATOS / "estado.json"
INDICE = DATOS / "actividades.json"
CAMPOS_INDICE = ("id", "nombre", "tipo", "inicio_local", "dist", "tiempo", "tiempo_mov", "fc", "fc_max", "cad",
                 "sube", "carga", "te_aer", "te_ana", "rpe", "archivo_md", "archivo_fit")


def cargar(p: Path, defecto: Any) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return defecto


def guardar(p: Path, obj: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf-8")


class Transitorio(Exception):
    """Garmin no responde ahora (5xx, 429 o red): se reintenta en la próxima sincronización."""


def cliente() -> GarminPersonalApiClient:
    clave = os.environ.get("GARMIN_PERSONAL_API_KEY", "").strip()
    if not clave:
        raise RuntimeError("falta el secreto GARMIN_PERSONAL_API_KEY")
    cache = Path(os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()) / "garmin-bearer.json"
    ultimo = ""
    for intento in range(4):
        try:
            with PersonalApiAuthenticator(bearer_token_cache_file=cache) as auth:
                token = auth.obtain_token(clave)
            return GarminPersonalApiClient(token.access_token)
        except HttpError as e:
            if e.status_code in (401, 403):
                raise
            ultimo = f"HTTP {e.status_code}"
        except Exception as e:  # noqa: BLE001 - errores de red
            ultimo = type(e).__name__
        time.sleep(20 * (intento + 1))
    raise Transitorio(ultimo)


class Registro:
    """Llama a la API sin que un fallo puntual tumbe la sincronización entera."""

    def __init__(self) -> None:
        self.fallos: list[str] = []

    def __call__(self, que: str, fn: Callable[[], Any]) -> Any:
        for intento in range(3):
            try:
                r = fn()
                time.sleep(0.25)
                return r
            except HttpError as e:
                if e.status_code in (429, 500, 502, 503, 504) and intento < 2:
                    time.sleep(5 * (intento + 1))
                    continue
                if e.status_code != 404:
                    self.fallos.append(f"{que}: HTTP {e.status_code}")
                return None
            except Exception as e:  # noqa: BLE001 - cualquier fallo se anota y se sigue
                self.fallos.append(f"{que}: {type(e).__name__}: {str(e)[:120]}")
                return None
        return None


def _etiqueta_te(x: Any) -> str | None:
    if not x:
        return None
    return {"RECOVERY": "recuperación", "BASE": "base", "TEMPO": "tempo", "THRESHOLD": "umbral",
            "VO2MAX": "VO2máx", "ANAEROBIC_CAPACITY": "capacidad anaeróbica", "SPEED": "velocidad",
            "LACTATE_THRESHOLD": "umbral", "AEROBIC_BASE": "base aeróbica", "NO_BENEFIT": "sin efecto"}.get(
        str(x).upper(), str(x).replace("_", " ").lower())


def _rpe(x: Any) -> float | None:
    """Garmin guarda el RPE de 10 a 100; 10 (=1/10) es lo que queda si no se valora en el reloj."""
    n = num(x)
    if not n or n <= 10:
        return None
    return n / 10


def _sensacion(x: Any) -> str | None:
    n = num(x)
    if n is None:
        return None
    return informe.SENSACION.get(int(round(n / 25) * 25))


def _inicio(item: dict, sdto: dict) -> str:
    s = str(item.get("startTimeLocal") or sdto.get("startTimeLocal") or item.get("startTimeGMT") or "")
    return s.replace("T", " ")[:19]


def _primero(*vals: Any) -> Any:
    for v in vals:
        n = num(v)
        if n is not None:
            return n
    return None


def _fuerza_garmin(item: dict, det: dict) -> list[dict]:
    sets = item.get("summarizedExerciseSets") or (det.get("summaryDTO") or {}).get("summarizedExerciseSets") or []
    out = []
    for s in sets if isinstance(sets, list) else []:
        cat = str(s.get("category") or s.get("subCategory") or "otro").lower()
        out.append({"ejercicio": fitmod.EJERCICIOS.get(cat, cat.replace("_", " ")), "series": int(num(s.get("sets")) or 0),
                    "reps": int(num(s.get("reps")) or 0),
                    "kg_max": round((num(s.get("volume")) or 0) / max(1, num(s.get("reps")) or 1) / 1000, 1) or None})
    return out


def procesar(api: Registro, c: GarminPersonalApiClient, item: dict, previo: dict | None, zonas: dict | None,
             refrescar: bool) -> dict:
    aid = int(item["activityId"])
    det = api(f"detalle {aid}", lambda: c.get_activity(aid)) or {}
    sdto = det.get("summaryDTO") or {}
    tipo = (item.get("activityType") or {}).get("typeKey") or (det.get("activityTypeDTO") or {}).get("typeKey") or "other"
    inicio = _inicio(item, sdto)
    anio = inicio[:4]

    fit_res, fit_rel = None, None
    guardado = previo.get("archivo_fit") if previo else None
    if previo and previo.get("fit") is not None and not os.environ.get("REPROCESAR"):
        fit_res, fit_rel = previo["fit"], guardado
    elif guardado and (RAIZ / guardado).exists():
        fit_rel = guardado
        try:
            fit_res = fitmod.analizar(fitmod.fit_desde_zip((RAIZ / guardado).read_bytes()), fc_max=CONF["fc_max"],
                                      techo_suave=CONF["techo_suave"], zonas_api=(zonas or {}).get("limites"))
        except Exception as e:  # noqa: BLE001
            api.fallos.append(f"análisis FIT {aid}: {type(e).__name__}: {str(e)[:100]}")
    elif CONF.get("descargar_fit", True):
        zbytes = api(f"FIT {aid}", lambda: c.download_activity(aid))
        if zbytes:
            fit_rel = f"datos/fit/{anio}/{inicio[:10]}_{aid}.zip"
            (RAIZ / fit_rel).parent.mkdir(parents=True, exist_ok=True)
            (RAIZ / fit_rel).write_bytes(zbytes)
            try:
                fit_res = fitmod.analizar(fitmod.fit_desde_zip(zbytes), fc_max=CONF["fc_max"], techo_suave=CONF["techo_suave"],
                                          zonas_api=(zonas or {}).get("limites"))
            except Exception as e:  # noqa: BLE001
                api.fallos.append(f"análisis FIT {aid}: {type(e).__name__}: {str(e)[:100]}")
    entreno = None
    if not previo or refrescar:
        w = api(f"entreno {aid}", lambda: c.get_activity_workouts(aid))
        w = as_list(w, "workouts") if not isinstance(w, list) else w
        if w and isinstance(w[0], dict):
            entreno = w[0].get("workoutName") or w[0].get("name")
    elif previo:
        entreno = previo.get("entreno")
    f = fit_res or {}
    act = {
        "id": aid,
        "nombre": item.get("activityName") or det.get("activityName"),
        "tipo": tipo,
        "inicio_local": inicio,
        "dist": _primero(item.get("distance"), sdto.get("distance"), f.get("distancia") if informe.con_distancia(tipo) else None),
        "tiempo": _primero(item.get("duration"), sdto.get("duration"), f.get("tiempo")),
        "tiempo_mov": _primero(item.get("movingDuration"), sdto.get("movingDuration")),
        "tiempo_total": _primero(item.get("elapsedDuration"), sdto.get("elapsedDuration"), f.get("tiempo_total")),
        "fc": _primero(item.get("averageHR"), sdto.get("averageHR"), f.get("fc")),
        "fc_max": _primero(item.get("maxHR"), sdto.get("maxHR"), f.get("fc_max")),
        "cad": _primero(item.get("averageRunningCadenceInStepsPerMinute"), sdto.get("averageRunCadence"), f.get("cadencia")),
        "sube": _primero(item.get("elevationGain"), sdto.get("elevationGain"), f.get("sube")),
        "baja": _primero(item.get("elevationLoss"), sdto.get("elevationLoss"), f.get("baja")),
        "kcal": _primero(item.get("calories"), sdto.get("calories"), f.get("kcal")),
        "carga": _primero(item.get("activityTrainingLoad"), sdto.get("activityTrainingLoad"), f.get("carga")),
        "te_aer": _primero(item.get("aerobicTrainingEffect"), sdto.get("trainingEffect"), f.get("te_aer")),
        "te_ana": _primero(item.get("anaerobicTrainingEffect"), sdto.get("anaerobicTrainingEffect"), f.get("te_ana")),
        "te_etiqueta": _etiqueta_te(item.get("trainingEffectLabel") or sdto.get("trainingEffectLabel")),
        "rpe": _rpe(sdto.get("directWorkoutRpe") or item.get("directWorkoutRpe")),
        "sensacion": _sensacion(sdto.get("directWorkoutFeel") if sdto.get("directWorkoutFeel") is not None else item.get("directWorkoutFeel"))
                     if _rpe(sdto.get("directWorkoutRpe") or item.get("directWorkoutRpe")) or num(sdto.get("directWorkoutFeel")) not in (None, 50.0) else None,
        "gap": _primero(item.get("avgGradeAdjustedSpeed"), sdto.get("avgGradeAdjustedSpeed")),
        "vo2max": _primero(item.get("vO2MaxValue"), sdto.get("vO2MaxValue")),
        "descripcion": (det.get("description") or item.get("description") or "").strip()[:400] or None,
        "entreno": entreno,
        "fuerza_garmin": _fuerza_garmin(item, det),
        "techo": CONF["techo_suave"] if informe.es_carrera(tipo) else None,
        "archivo_fit": fit_rel,
        "fit": fit_res,
    }
    nombre = f"{inicio[:10]}_{inicio[11:13]}{inicio[14:16]}_{tipo}_{aid}.md"
    act["archivo_md"] = f"actividades/{anio}/{nombre}"
    (RESUMEN / act["archivo_md"]).parent.mkdir(parents=True, exist_ok=True)
    (RESUMEN / act["archivo_md"]).write_text(informe.ficha(act), encoding="utf-8")
    guardar(DATOS / "actividades" / anio / f"{aid}.json", {"act": act, "garmin_lista": item, "garmin_detalle": det})
    return act


def buscar(api: Registro, c: GarminPersonalApiClient, desde: date, hasta: date) -> list[dict] | None:
    todos, inicio = [], 0
    while True:
        pagina = api("lista de actividades", lambda: c.search_activities(start=inicio, limit=100, start_date=desde, end_date=hasta))
        if pagina is None:
            return None
        pagina = pagina if isinstance(pagina, list) else as_list(pagina, "activityList", "activities")
        todos += [p for p in pagina if isinstance(p, dict) and p.get("activityId")]
        if len(pagina) < 100:
            return todos
        inicio += 100


def leer_salud(api: Registro, c: GarminPersonalApiClient, a: date, b: date, crudo: Path) -> dict:
    dias: dict = {}
    llamadas = [
        ("sueño", 31, c.get_daily_sleep_summaries, saludmod.sueno),
        ("resúmenes diarios", 28, c.get_daily_summaries, saludmod.resumenes),
        ("VFC", 31, c.get_daily_hrv_summaries, saludmod.vfc),
        ("Body Battery", 31, c.get_daily_body_battery, saludmod.body_battery),
        ("VO2máx", 365, c.get_daily_vo2_max, saludmod.vo2max),
        ("peso", 90, c.get_weight_measurements, saludmod.peso),
    ]
    for nombre, paso, fn, extraer in llamadas:
        for x, y in rango(a, b, paso):
            r = api(nombre, lambda fn=fn, x=x, y=y: fn(x, y))
            if r is None:
                continue
            try:
                extraer(r, dias)
            except Exception as e:  # noqa: BLE001
                api.fallos.append(f"lectura de {nombre}: {type(e).__name__}: {str(e)[:100]}")
            if y == b:  # guarda la respuesta más reciente tal cual, para revisar formatos
                guardar(crudo / f"{nombre.replace(' ', '_')}.json", r if len(json.dumps(r, default=str)) < 200_000 else "(demasiado grande)")
    ayer = b - timedelta(days=1)
    for nombre, fn, extraer in [("edad física", c.get_fitness_age, saludmod.edad_fisica), ("SpO2", c.get_daily_spo2, saludmod.spo2)]:
        r = api(nombre, lambda fn=fn: fn(ayer))
        if r is None:
            continue
        guardar(crudo / f"{nombre.replace(' ', '_')}.json", r if len(json.dumps(r, default=str)) < 200_000 else "(demasiado grande)")
        try:
            extraer(r, dias, ayer.isoformat())
        except Exception as e:  # noqa: BLE001
            api.fallos.append(f"lectura de {nombre}: {type(e).__name__}: {str(e)[:100]}")
    return dias


def unir_salud(nuevos: dict) -> dict:
    por_mes: dict[str, dict] = {}
    for fecha, vals in nuevos.items():
        por_mes.setdefault(fecha[:7], {})[fecha] = vals
    for mes, dias in por_mes.items():
        p = DATOS / "salud" / f"{mes}.json"
        actual = cargar(p, {})
        for fecha, vals in dias.items():
            actual.setdefault(fecha, {}).update(vals)
        guardar(p, dict(sorted(actual.items())))
    todo: dict = {}
    for p in sorted((DATOS / "salud").glob("*.json"))[-13:]:
        todo.update(cargar(p, {}))
    for fecha, x in CONF.get("correcciones", {}).items():  # días en los que otra persona llevó el reloj
        if fecha in todo:
            todo[fecha] = {k: v for k, v in todo[fecha].items() if k not in x.get("quitar", [])}
    return todo


def escribir_indice(indice: dict) -> list[dict]:
    lista = sorted(indice.values(), key=lambda a: a["inicio_local"], reverse=True)
    guardar(INDICE, lista)
    with open(DATOS / "actividades.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(CAMPOS_INDICE)
        for a in lista:
            w.writerow([a.get(k) if a.get(k) is not None else "" for k in CAMPOS_INDICE])
    return lista


def leer_opciones(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="sync.py", description="Descarga tus datos de Garmin y los resume en tu ordenador.")
    p.add_argument("--dias", type=int, help="días hacia atrás que se revisan (por defecto, los de config.json)")
    p.add_argument("--solo-resumen", action="store_true",
                   help="rehace ULTIMO.md, app.json y los índices con lo ya descargado, sin conectar con Garmin")
    op = p.parse_args(argv)
    if op.dias is not None and op.dias < 1:
        p.error("--dias debe ser 1 o más")
    return op


def main(argv: list[str] | None = None) -> int:
    op = leer_opciones(argv)
    if op.solo_resumen and not INDICE.exists():
        print("Todavía no hay datos descargados: ejecuta antes python sync.py")
        return 1
    ahora = ahora_madrid()
    hoy = ahora.date()
    estado = cargar(ESTADO, {})
    primera = not estado.get("ultima")
    dias = op.dias or int(os.environ.get("DIAS") or 0) or (CONF["dias_primera_vez"] if primera else CONF["dias_normal"])
    desde = hoy - timedelta(days=dias)
    api = Registro()
    avisos: list[str] = []
    indice = {a["id"]: a for a in cargar(INDICE, [])}
    salud_todo: dict = {}

    transitorio = False
    try:
        c = None if op.solo_resumen else cliente()
    except HttpError as e:
        avisos.append(f"Garmin ha rechazado la clave personal (HTTP {e.status_code}): seguramente ha caducado o se borró. "
                      "Crea otra en connect.garmin.com/app/settings/personalApiToken y pégala en GitHub, en "
                      "Settings > Secrets and variables > Actions > GARMIN_PERSONAL_API_KEY.")
        c = None
    except Transitorio as e:
        avisos.append(f"Garmin no respondió a las {ahora:%H:%M} ({e}). No es un problema de la clave: "
                      "se reintenta solo en la próxima sincronización. Los datos de abajo son los de la anterior.")
        c, transitorio = None, True
    except Exception as e:  # noqa: BLE001
        avisos.append(f"No he podido conectar con Garmin: {type(e).__name__}: {str(e)[:150]}")
        c = None

    zonas = estado.get("zonas")
    if c is not None:
        z = api("zonas de FC", lambda: c.get_heart_rate_zones())
        zonas = (saludmod.zonas_carrera(z) if z is not None else None) or zonas
        crudo = DATOS / "crudo"
        if z is not None:
            guardar(crudo / "zonas.json", z)
        lista = buscar(api, c, desde, hoy)
        if lista is not None:
            if lista:
                guardar(crudo / "actividad_lista.json", lista[0])
            vistos = set()
            for item in sorted(lista, key=lambda x: str(x.get("startTimeLocal"))):
                aid = int(item["activityId"])
                if str(aid) in EXCLUIR:
                    continue
                vistos.add(aid)
                previo_full = cargar(DATOS / "actividades" / str(item.get("startTimeLocal", ""))[:4] / f"{aid}.json", {}).get("act")
                reciente = a_fecha(item.get("startTimeLocal")) and a_fecha(item.get("startTimeLocal")) >= hoy - timedelta(days=CONF["dias_refrescar_detalle"])
                if aid in indice and previo_full and not reciente and not os.environ.get("REPROCESAR"):
                    continue
                act = procesar(api, c, item, previo_full, zonas, refrescar=bool(reciente))
                indice[aid] = {k: act.get(k) for k in CAMPOS_INDICE}
            for aid, a in list(indice.items()):  # borradas en Garmin dentro de la ventana: fuera también sus archivos
                fa = a_fecha(a["inicio_local"])
                if (fa and desde <= fa <= hoy and aid not in vistos) or str(aid) in EXCLUIR:
                    indice.pop(aid)
                    for rel in (f"resumen/{a.get('archivo_md')}" if a.get("archivo_md") else None, a.get("archivo_fit"),
                                f"datos/actividades/{a['inicio_local'][:4]}/{aid}.json"):
                        if rel and (RAIZ / rel).exists():
                            (RAIZ / rel).unlink()
            if indice:
                ult = max(indice.values(), key=lambda a: a["inicio_local"])
                det = cargar(DATOS / "actividades" / ult["inicio_local"][:4] / f"{ult['id']}.json", {}).get("garmin_detalle")
                if det:
                    guardar(crudo / "actividad_detalle.json", det)
        salud_nuevos = leer_salud(api, c, desde, hoy, crudo)
        salud_todo = unir_salud(salud_nuevos)
        estado["ultima"] = ahora.isoformat(timespec="minutes")
        estado["zonas"] = zonas
    else:
        salud_todo = unir_salud({})

    lista = escribir_indice(indice)
    if api.fallos:
        avisos.append("Lecturas que fallaron en esta sincronización: " + "; ".join(sorted(set(api.fallos))[:8]))
    avisos += informe.avisos_salud(lista, salud_todo, hoy)
    generado = f"el {f_fecha_larga(hoy)} a las {ahora:%H:%M}"
    RESUMEN.mkdir(parents=True, exist_ok=True)
    app = informe.app_json(lista, salud_todo, hoy, ahora.isoformat(timespec="minutes"), avisos, zonas,
                           historia=CONF.get("dias_historia", 180), marcas=cargar(RAIZ / "marcas.json", []))
    try:  # rutas, gráficas e intensidad de las carreras: si algo falla, se queda lo de la última vez
        app["carreras"], sem = trazos.detalle(lista, lunes(hoy))
        app["inten"] = {"lim": [trazos.SUAVE, trazos.FUERTE], "sem": sem}
    except Exception as e:  # noqa: BLE001
        print(f"Detalle de las carreras: {type(e).__name__}: {e}")
        previo = cargar(RESUMEN / "app.json", {})
        app.update({k: previo[k] for k in ("carreras", "inten") if k in previo})
    (RESUMEN / "app.json").write_text(json.dumps(app, ensure_ascii=False, separators=(",", ":"), default=str) + "\n", encoding="utf-8")
    (RESUMEN / "ULTIMO.md").write_text(
        informe.ultimo(lista, salud_todo, hoy, generado, avisos, zonas, CONF["dias_resumen"], CONF["semanas_resumen"]),
        encoding="utf-8")
    estado["fallos"] = api.fallos[:20]
    guardar(ESTADO, estado)
    print(f"Actividades en el índice: {len(lista)} · días de salud: {len(salud_todo)} · fallos: {len(api.fallos)}")
    for a in avisos:
        print("AVISO:", a)
    return 1 if c is None and not transitorio and not op.solo_resumen else 0


if __name__ == "__main__":
    sys.exit(main())
