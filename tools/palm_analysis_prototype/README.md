# Prototipo de medición OpenCV — Fase C.0

Prototipo **aislado** para medir la precisión de un algoritmo OpenCV de
detección de líneas de la palma antes de integrar nada a ORATHUM.

> **Estado:** hipótesis a medir. No está integrado al backend, frontend,
> schemas, migraciones ni flujo de pagos. No usa la IA de la app.
> La validación real requiere fotos reales de palmas.

## Estructura

```
tools/palm_analysis_prototype/
├─ analyze.py              # CLI: procesa un directorio de fotos
├─ pipeline.py             # analyze_palm(image_path): segmentación, crestas, esqueleto, clasificación
├─ overlay.py              # render_overlay(...): PNG con ROI y líneas
├─ report.py               # metrics.csv + report.json
├─ requirements.txt        # opencv-python, numpy, Pillow (solo prototipo)
├─ samples/                # fotos reales del usuario (ignoradas por git)
│  └─ README.md
├─ samples_synthetic/      # 3 imágenes sintéticas para smoke test
│  ├─ generate_synthetic.py
│  └─ synthetic_0*.png
├─ output/                 # overlays + CSV + JSON generados (ignorado por git)
└─ .venv/                  # entorno aislado (ignorado por git)
```

## Instalación (venv aislado)

Desde la raíz del repo:

```powershell
python -m venv tools/palm_analysis_prototype/.venv
.\tools\palm_analysis_prototype\.venv\Scripts\python.exe -m pip install -r tools\palm_analysis_prototype\requirements.txt
```

No toca `backend/venv` ni `backend/requirements.txt`.

## Cómo ejecutar

### 1. Colocar fotos reales

Copiá 10-15 fotos de palmas en `tools/palm_analysis_prototype/samples/`.
Variá luz, ángulo, tono de piel y fondo. Formatos: jpg, jpeg, png, webp.

### 2. Correr el análisis

```powershell
.\tools\palm_analysis_prototype\.venv\Scripts\python.exe tools\palm_analysis_prototype\analyze.py `
  --input tools\palm_analysis_prototype\samples\ `
  --output tools\palm_analysis_prototype\output\
```

Salidas en `output/`:

- `{nombre}_overlay.png` por imagen
- `metrics.csv`
- `report.json`

### Smoke test sintético

```powershell
.\tools\palm_analysis_prototype\.venv\Scripts\python.exe tools\palm_analysis_prototype\samples_synthetic\generate_synthetic.py
.\tools\palm_analysis_prototype\.venv\Scripts\python.exe tools\palm_analysis_prototype\analyze.py `
  --input tools\palm_analysis_prototype\samples_synthetic\ `
  --output tools\palm_analysis_prototype\output\
```

Las sintéticas **no** son validación real: solo confirman que el pipeline
corre de punta a punta.

## Pipeline (resumen)

1. Carga con corrección EXIF (`PIL.ImageOps.exif_transpose`).
2. Máscara de piel HSV: H ∈ [0,25] ∪ [160,180], S ∈ [40,170], V ∈ [80,220].
3. Contorno de piel más grande → bounding box (ROI de la mano).
4. Dentro del ROI: gris → CLAHE → filtro bilateral → Sobel X/Y →
   suavizado Gaussiano de la magnitud → umbral adaptativo → CLOSE+OPEN →
   esqueleto (Zhang-Suen o `ximgproc`). El suavizado y el CLOSE 5×5
   estabilizan bordes dobles de cada pliegue antes de esqueletonizar.
5. Polilíneas esqueleto → Douglas-Peucker (ε = 0.5% del ROI).
6. Se descartan líneas < 15% del ancho del ROI.
7. Clasificación heurística por posición relativa al ROI:
   - Corazón: `cy < 0.45`, ángulo < 30°.
   - Cabeza: `0.45 <= cy < 0.65`, ángulo < 30°.
   - Vida: `cx < 0.40`, vertical/curva, se extiende hacia abajo y empieza
     en la palma (`top_y >= 0.20`, no en los dedos).
8. Confianza = `longitud_normalizada * continuidad * coherencia_anatomica`.
   `continuidad = 0.5 + 0.5 * (píxeles de la ruta con grado 1-2 en el esqueleto)`;
   `longitud_normalizada = min(1, largo / (0.35 * dimensión mayor del ROI))`.

Puntos de salida normalizados 0..1 respecto a la **imagen original**.

## Limitaciones conocidas

- El gradiente de Sobel suele generar bordes dobles en cada pliegue; el
  suavizado + cierre morfológico los reduce, pero no los elimina siempre.
- Fotos con fondo similar al tono de piel, sombras fuertes o baja resolución
  pueden degradar la máscara de piel y el ROI.
- La clasificación es geométrica y fija; no aprende de datos.
- El prototipo mide; no promete precisión. Con fotos reales se decide si
  pasamos a C.1 o evaluamos alternativas (MediaPipe Hands, modelo entrenado
  o fallback con contrato estricto de no inventar).

## Privacidad

Las fotos reales se guardan solo en `samples/` local; está ignorado por git.
No se suben a ningún servicio.
