# Documento Maestro de Transformación ORATHUM

**Versión:** 1.0  
**Alcance:** identidad, embudo, Guardián, reglas de IA y criterios de aceptación.  
**Estado:** Fases A+B aprobadas e implementadas en un mismo commit.

---

## 1. Identidad

- **Nombre de producto:** ORATHUM.
- **Tagline:** *Cada señal guarda una historia.*
- **Promesa:** lecturas simbólicas personalizadas que parten de una señal gratuita y se profundizan solo si la persona lo elige.
- **Tono:** íntimo, sereno, contemplativo y preciso. Sin promesas absolutas, sin diagnósticos médicos, legales ni financieros.
- **Territorio visual:** noche profunda, bosque, oro antiguo, marfil y un acento de borgoña. La luz dorada aparece como presencia y guía, nunca como espectáculo.

## 2. Sistema visual

### Paleta semántica

| Token | Hex | Rol |
|---|---|---|
| `orathum-deep` | `#090F13` | Fondo profundo, skills y base de infografía |
| `orathum-night` | `#101B20` | Fondo principal de interfaz y capas |
| `orathum-forest` | `#182A2B` | Superficies, tarjetas y contenedores |
| `orathum-gold` | `#B99A62` | Acento primario, foco, bordes y luz |
| `orathum-ivory` | `#E9E0CD` | Texto principal y elementos de alto contraste |
| `orathum-burgundy` | `#713F4C` | Acento secundario y matices de profundidad |

- **Tipografías:** `Cormorant Garamond` para títulos y citas; `Manrope` para interfaz y cuerpo. Se mantienen las fuentes ya cargadas.
- **Contraste:** el texto principal usa `orathum-ivory` sobre `orathum-deep`, `orathum-night` o `orathum-forest`; verificar AA en botones dorados con texto `orathum-deep`.
- **Texturas:** grano sutil, campo de estrellas con marfil/oro y halos radiales oro/borgoña.
- **Marca vectorial:** estrella de cuatro puntas extraída del halo del Guardián en `frontend/public/orathum-mark.svg`; favicon e iconos PWA derivados de la misma marca.

### Uso de marca

- El nombre visible es **ORATHUM** en header, footer, títulos dinámicos, metadatos, PWA, API, documentación, infografía y nombre de archivo de descarga (`lectura-orathum-*.png`).
- Quedan fuera de Fase A los identificadores internos: `SESSION_COOKIE_NAME`, nombre de base de datos, claves `esoterico:` de `sessionStorage` y emails mock `@esoterico.dev`. Se abordan en Fase F con plan de migración.
- La carpeta del repositorio, el package name y los identificadores técnicos internos no se renombran en esta fase.

## 3. Guardián del Conocimiento

- **Qué es:** mascota/personaje visual de ORATHUM. No es narrador en primera persona ni asistente conversacional.
- **Postura oficial:** palmas juntas con luz dorada, en actitud de introspección. Decisión cerrada; no modificar la pose.
- **Asset master:** `frontend/public/guardian.png` (1024 × 1280, fondo transparente). No incrustar texto en la imagen.
- **Variantes:**
  - `guardian.webp`, `guardian.avif`: presencia completa.
  - `guardian-square.png`, `guardian-square.webp`, `guardian-square.avif`: recorte cuadrado centrado en halo y palmas para el ritual de carga.
- **Implementación:** `frontend/src/shared/ui/GuardianPresence.tsx` con `variant: 'hero' | 'loading' | 'subtle'` y `className`. Usa `<picture>` con AVIF, WebP y PNG de fallback.
- **Usos aprobados:**
  - **Hero de `HomePage`:** presencia completa, lazy-load y `decoding="async"`.
  - **`LoadingRitual`:** recorte cuadrado del halo y las palmas.
  - **`TeaserPage`:** presencia discreta junto al CTA/oferta de lectura completa.
- **Uso no aprobado:** no colocar al Guardián completo en el header. El header usa únicamente la estrella vectorial del halo como logo.
- **Accesibilidad:** el Guardián del hero tiene texto alternativo descriptivo; en loading y oferta se trata como decorativo (`alt=""`) para no competir con el contenido.

## 4. Embudo sin precios en catálogo

### Regla de negocio

1. El catálogo público (`/` y `GET /api/v1/experiences/`) **no expone precios** ni moneda.
2. La ficha de una experiencia puede exponer el detalle interno necesario, pero la UI no muestra el precio durante la exploración ni en la captura.
3. La primera señal es gratuita y se muestra en `TeaserPage` sin overlay de líneas.
4. **Antes del CTA de login/checkout**, `TeaserPage` muestra una oferta clara con:
   - precio formateado,
   - qué incluye la lectura completa,
   - condiciones de pago único,
   - CTA de ingreso (si no hay sesión) o formulario de pago (si hay sesión).
5. `PaymentForm` muestra “Total a pagar” y procesa el pago con el monto recibido del backend; el cobro real siempre se calcula server-side desde `experience.price` en base de datos.
6. La respuesta de `generate-teaser` incluye `price` y `currency` para alimentar la oferta sin volver a exponer precios en el catálogo.

### Contratos

- `GET /api/v1/experiences/` → `list[ExperienceCatalogRead]`: `id`, `slug`, `name`, `description`, `input_type`. Sin `price` ni `currency`.
- `GET /api/v1/experiences/{slug}` → `ExperienceDetailRead`: incluye precio y moneda para detalle/oficio interno.
- `POST /api/v1/orders/{id}/generate-teaser` → incluye `teaser`, `experience`, `price`, `currency`, contexto y metadatos de IA.
- `POST /api/v1/payments/create-preference` → sin cambios en la lógica de cobro; sigue exigiendo autenticación y validando propiedad del pedido.

### Copy de catálogo

- Badge principal en tarjetas: **“Primera señal gratis”**.
- La ficha de experiencia mantiene “primera revelación gratuita” y menciona el pago único sin mostrar montos.
- `PaymentForm` ya no contiene tarjeta, vencimiento, CVV, titular, documento ni email de prueba precargados. El email del pagador se toma de la sesión autenticada.

## 5. Reglas de IA

### Quiromancia

- La IA no debe inventar líneas ni coordenadas.
- En Fase C se incorporará análisis visual determinista con OpenCV/NumPy:
  - detectar o marcar `detected: false`; nunca rellenar puntos por inferencia del modelo;
  - coordenadas normalizadas 0..1 guardadas en la orden;
  - lectura completa recibe el análisis estructurado;
  - overlay SVG en `ResultPage` y composición de infografía en backend como fuente de la descarga;
  - el teaser gratuito muestra la foto sin overlay.
- Hasta Fase C, el comportamiento actual de IA para imagen se mantiene sin cambios funcionales.

### Numerología

- Método pitagórico actual aprobado como oficial: normalización sin tildes, mapeo A=1..I=9/J=1.., reducción con números maestros 11/22/33.
- Los números calculados deben persistirse como JSON estructurado en la orden.
- La IA recibe los valores ya calculados; si menciona un número no calculado, se regenera o se usa una plantilla determinista de fallback.
- Los números calculados se muestran al usuario como parte del valor de la lectura.

### Reglas generales

- Las lecturas son simbólicas, no diagnósticos ni certezas absolutas.
- El texto de teaser se mantiene breve y sin revelar la lectura completa.
- Cualquier cambio de proveedor o modelo debe conservar el failover y el contrato de respuesta JSON (`frase_impacto`, `desarrollo_breve`, `consejo_simbolico`).

## 6. Fases

| Fase | Alcance | Estado |
|---|---|---|
| A | Identidad ORATHUM, tokens, reskin, Guardián, PWA, documentación y branding | Ejecutada junto a B |
| B | Embudo sin precios en catálogo/API, oferta en teaser, limpieza de datos de prueba en pago | Ejecutada junto a A |
| C | Visión computacional para quiromancia, overlay y composición de infografía | Pendiente de aprobación |
| D | Numerología determinista persistida, visible y validada | Pendiente de aprobación |
| E | QA, tests automatizados y E2E versionado | Pendiente de aprobación |
| F | Deuda técnica: cookie/DB/sessionStorage/mock emails, MediaPipe, migración `google.generativeai` → `google.genai` | Planificada aparte |

## 7. Criterios de aceptación Fase A+B

- [x] `npm run lint` y `npm run build` sin errores.
- [x] `py_compile` de todos los archivos backend modificados sin errores.
- [x] Landing muestra Guardián en el hero y branding ORATHUM en title, header, footer y PWA.
- [x] Catálogo y ficha no muestran precios; la API pública de catálogo no incluye `price`/`currency`.
- [x] `TeaserPage` muestra oferta con precio y contenido antes del CTA de login/checkout.
- [x] `PaymentForm` no contiene datos de prueba precargados y conserva el pago MP funcional.
- [x] `LoadingRitual` muestra el recorte cuadrado del Guardián.
- [x] `TeaserPage` muestra el Guardián discreto junto a la oferta.
- [x] `ResultPage` muestra marca ORATHUM y descarga `lectura-orathum-*.png`.
- [x] El flujo E2E completo conserva order MP, pago aprobado, migración guest→user y descarga PNG.
- [x] No se modifican cookie de sesión, nombre de DB, claves `esoterico:` ni emails mock.

## 8. Riesgos y pendientes conocidos

- Los videos de introducción (`welcome-ritual.mp4`, `welcome-numerology.mp4`) no se modifican en esta fase y pueden contener branding anterior.
- `google.generativeai` está deprecado; la migración a `google.genai` queda para Fase F.
- La base de datos, cookies y claves de sesión mantienen nombres internos `esoterico` por compatibilidad.
- El asset master del Guardián queda versionado en `frontend/public/guardian.png`; si se reemplaza por una versión definitiva, regenerar variantes y no sobrescribir sin aprobación.
