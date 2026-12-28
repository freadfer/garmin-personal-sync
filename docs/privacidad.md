# Privacidad y uso seguro

Los datos de Garmin pueden revelar mucho más que deporte: domicilio y lugares frecuentes, horarios, sueño, peso, estrés, frecuencia cardíaca, viajes y rutinas. Trátalos como datos sensibles aunque una parte parezca inofensiva.

## Reglas básicas

1. **Código público, datos privados.** Este repositorio es para código y documentación. Tus datos deben quedarse en tu equipo o en un repositorio privado.
2. **No hagas commit de datos.** `datos/`, `resumen/`, `plan/`, `config.json` y los archivos FIT están ignorados por Git en este proyecto. Comprueba `git status` antes de cualquier push.
3. **Clave fuera del código.** La clave de la API personal va en una variable de entorno o en el almacén de secretos de tu proveedor de CI. Nunca en un archivo versionado.
4. **Minimiza al compartir.** Para pedir ayuda, comparte el error y un ejemplo sintético. No compartas rutas completas, fechas exactas, métricas de salud ni capturas con identificadores.
5. **Revisa los resúmenes.** Incluso un resumen sin coordenadas puede identificar rutinas, competiciones, lesiones o lugares por combinación de fecha, distancia y ritmo.
6. **Automatización con cuidado.** Si usas GitHub Actions para sincronizar y guardar resultados, hazlo en un repositorio privado, con permisos mínimos y revisando quién tiene acceso.

## Qué hace este código para reducir exposición

- No incluye datos personales ni configuración real.
- La clave se lee de `GARMIN_PERSONAL_API_KEY`.
- Las rutas resumidas recortan el inicio y el final y se normalizan sin coordenadas.
- Los directorios de salida están excluidos por `.gitignore`.

Eso no convierte en seguro publicar los resultados: la protección principal es no subirlos.
