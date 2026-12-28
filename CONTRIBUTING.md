# Contribuir

Gracias por mejorar el proyecto.

- No incluyas datos personales, rutas, archivos FIT, claves ni capturas identificables en issues o pull requests.
- Usa ejemplos sintéticos para reproducir errores.
- Mantén los cambios pequeños y explica qué problema resuelven.
- Ejecuta las pruebas antes de enviar:

```bash
python -m unittest discover -s tests
python -m compileall -q sync.py garmin_resumen
```

Si un cambio afecta a privacidad, descríbelo expresamente en la pull request.
