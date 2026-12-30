# Garmin Personal Sync

[![Tests](https://github.com/freadfer/garmin-personal-sync/actions/workflows/tests.yml/badge.svg)](https://github.com/freadfer/garmin-personal-sync/actions/workflows/tests.yml) ![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white) ![Licencia Apache-2.0](https://img.shields.io/badge/licencia-Apache--2.0-green)

**Tus datos de Garmin, en tu ordenador y en Markdown.** Descarga tus actividades, sueño, pulso y
carga con la API personal oficial y los convierte en resúmenes fáciles de leer, sin subirlos a ningún servidor.

| Entrada | Salida local | Para qué |
|---|---|---|
| API personal de Garmin | `resumen/ULTIMO.md` | Ver dos semanas de un vistazo |
| Actividades y archivos FIT | Una ficha por actividad | Ritmos, pulso, zonas y deriva |
| Salud diaria | JSON mensual | Sueño, VFC, Body Battery y pasos |

Mira un [ejemplo de salida con cifras inventadas](examples/salida-sintetica.md).

> **Privacidad primero.** Este repositorio contiene solo código. Tus datos (`datos/`, `resumen/` y
> `config.json`) están excluidos por `.gitignore` y no deben subirse a un repositorio público:
> incluyen salud, rutas y rutinas.

## Puesta en marcha

Necesitas Python 3.12 o posterior y una [clave de la API personal de Garmin](https://connect.garmin.com/app/settings/personalApiToken)
de tu propia cuenta. Descarga este repositorio y, dentro de su carpeta:

**Windows (PowerShell)**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item examples\config.example.json config.json
$env:GARMIN_PERSONAL_API_KEY = "tu-clave-personal"
python sync.py
```

Si PowerShell bloquea la activación, usa `Set-ExecutionPolicy -Scope Process Bypass` solo en esa ventana.

**macOS y Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp examples/config.example.json config.json
export GARMIN_PERSONAL_API_KEY="tu-clave-personal"
python sync.py
```

Edita `config.json` con tu frecuencia cardíaca máxima y tu techo de pulso para rodajes suaves. Los
valores de ejemplo son genéricos, no recomendaciones médicas ni de entrenamiento.

## Opciones

```bash
python sync.py --dias 60        # revisa los últimos 60 días
python sync.py --solo-resumen   # rehace el resumen sin conectar con Garmin
```

Variables de entorno opcionales:

- `GARMIN_SYNC_TIMEZONE`: zona horaria, por ejemplo `Europe/Madrid`.
- `GARMIN_EASY_HR` y `GARMIN_HARD_HR`: umbrales para clasificar la intensidad.
- `REPROCESAR=1`: vuelve a analizar actividades ya descargadas.

## Qué genera

- `resumen/ULTIMO.md`: resumen de las últimas dos semanas.
- `resumen/actividades/AAAA/*.md`: una ficha por actividad, con ritmos, pulso, zonas, vueltas, parciales, deriva y paradas.
- `datos/actividades.json` y `datos/actividades.csv`: índice de actividades.
- `datos/actividades/AAAA/<id>.json`: datos completos de cada actividad.
- `datos/fit/AAAA/*.zip`: archivo FIT original del reloj.
- `datos/salud/AAAA-MM.json`: salud diaria.
- `resumen/app.json`: datos compactos para una app o un asistente de IA.

Las distancias, tiempos y ritmos proceden de Garmin Connect. El detalle segundo a segundo del FIT se usa para parciales, pulso, zonas, deriva y paradas. Las rutas resumidas se recortan en los primeros y últimos 400 metros y se guardan como forma normalizada, sin coordenadas.

## Uso con GitHub Actions

Si quieres automatizarlo, hazlo en un **repositorio privado separado** que contenga tu copia y tus datos, y guarda la clave como secreto `GARMIN_PERSONAL_API_KEY`. No actives una sincronización que haga commit de `datos/` o `resumen/` en un repositorio público.

Consulta [docs/privacidad.md](docs/privacidad.md) antes de automatizar nada.

## Seguridad

- Nunca pegues tu clave de Garmin en código, issues, capturas o chats.
- No subas `config.json`, archivos FIT, rutas, datos de salud ni resúmenes personales.
- Si compartes un ejemplo, usa datos sintéticos y revisa fechas, lugares y métricas que puedan identificarte.

## Preguntas frecuentes

**¿Sube mis datos a algún servidor?** No por diseño: descarga de Garmin y escribe en local. Si automatizas con Actions, hazlo en repo privado.

**¿Sirve para otra persona?** Solo con su propia clave y consentimiento. No compartas claves.

**¿Es consejo médico/de entrenamiento?** No. Resume datos; umbrales son configuración tuya.

**¿Qué pasa si Garmin cambia la API?** Puede romperse; revisa releases y no dependas de esto para salud crítica.

## Próximos pasos

- Instalable con `pipx` y comando `garmin-sync`.
- Tests con un FIT sintético.
- Panel local opcional, sin nube.

## Estado

Proyecto personal abierto para reutilización y mejora. No está afiliado a Garmin. La disponibilidad y condiciones de la API personal dependen de Garmin y de tu cuenta.

## Licencia

Apache-2.0. Consulta [LICENSE](LICENSE).

## Contribuir / Contributing

**Good first issues:** busca la etiqueta `good first issue`. Titular en inglés y detalle en español. Sin datos reales de salud, rutas ni rutinas: solo ejemplos sintéticos.

