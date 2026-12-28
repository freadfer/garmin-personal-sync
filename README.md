# Garmin Personal Sync

Herramienta en Python para descargar **tus propios datos** de Garmin mediante la API personal oficial y convertirlos en resúmenes locales fáciles de leer: actividades, archivos FIT, sueño, variabilidad de la frecuencia cardíaca, frecuencia cardíaca en reposo, Body Battery, estrés, pasos, VO2máx y peso.

> **Privacidad primero:** este repositorio contiene solo código. No contiene datos de ninguna persona. Los datos descargados (`datos/`, `resumen/`, `config.json`) están excluidos por `.gitignore` y **no deben subirse a un repositorio público**: incluyen salud, rutas GPS y rutinas diarias.

## Qué genera

- `resumen/ULTIMO.md`: resumen de las últimas dos semanas.
- `resumen/actividades/AAAA/*.md`: una ficha por actividad, con ritmos, pulso, zonas, vueltas, parciales, deriva y paradas.
- `datos/actividades.json` y `datos/actividades.csv`: índice de actividades.
- `datos/actividades/AAAA/<id>.json`: datos completos de cada actividad.
- `datos/fit/AAAA/*.zip`: archivo FIT original del reloj.
- `datos/salud/AAAA-MM.json`: salud diaria.
- `resumen/app.json`: datos compactos para una app o un asistente de IA.

Las distancias, tiempos y ritmos proceden de Garmin Connect. El detalle segundo a segundo del FIT se usa para parciales, pulso, zonas, deriva y paradas. Las rutas resumidas se recortan en los primeros y últimos 400 metros y se guardan como forma normalizada, sin coordenadas.

## Requisitos

- Python 3.12 o compatible.
- Una clave de la API personal de Garmin para tu propia cuenta.
- Dependencias de `requirements.txt`.

## Puesta en marcha local

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp examples/config.example.json config.json
export GARMIN_PERSONAL_API_KEY="tu-clave-personal"
python sync.py
```

Edita `config.json` con tu frecuencia cardíaca máxima y tu techo de pulso para rodajes suaves. Los valores de ejemplo son genéricos, no recomendaciones médicas ni de entrenamiento.

Variables opcionales:

- `GARMIN_SYNC_TIMEZONE`: zona horaria, por ejemplo `Europe/Madrid`.
- `GARMIN_EASY_HR` y `GARMIN_HARD_HR`: umbrales para clasificar intensidad.
- `DIAS`: días hacia atrás que se revisan en una ejecución.
- `REPROCESAR=1`: vuelve a analizar actividades ya descargadas.

## Uso con GitHub Actions

Si quieres automatizarlo, hazlo en un **repositorio privado separado** que contenga tu copia y tus datos, y guarda la clave como secreto `GARMIN_PERSONAL_API_KEY`. No actives una sincronización que haga commit de `datos/` o `resumen/` en un repositorio público.

Consulta [docs/privacidad.md](docs/privacidad.md) antes de automatizar nada.

## Seguridad

- Nunca pegues tu clave de Garmin en código, issues, capturas o chats.
- No subas `config.json`, archivos FIT, rutas, datos de salud ni resúmenes personales.
- Si compartes un ejemplo, usa datos sintéticos y revisa fechas, lugares y métricas que puedan identificarte.

## Estado

Proyecto personal abierto para reutilización y mejora. No está afiliado a Garmin. La disponibilidad y condiciones de la API personal dependen de Garmin y de tu cuenta.

## Licencia

MIT. Consulta [LICENSE](LICENSE).
