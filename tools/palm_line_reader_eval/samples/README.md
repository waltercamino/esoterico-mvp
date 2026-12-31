# Muestras para evaluacion (Fase C.4)

Coloca aqui 15-30 fotos reales de palmas para medir el modelo Palm Line Reader.

Recomendaciones:
- Variar luz (interior/exterior, sombra, flash), angulo y distancia.
- Variar tono de piel.
- Incluir mano izquierda y derecha.
- Fotografias propias o con permiso explicito; NO subir fotos de terceros sin consentimiento.
- Formatos: jpg, jpeg, png, webp, bmp, tif.

Las fotos NO se versionan (ver `.gitignore` de la raiz). Solo este README se conserva.

Ejecutar la evaluacion:

```powershell
.\.venv\Scripts\python.exe evaluate.py
```

Resultados en `output/metrics.csv`, `output/report.json` y `output/{nombre}_overlay.png`.
