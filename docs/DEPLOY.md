# Deploy de ORATHUM

## Stack
- Frontend: Vercel (gratis)
- Backend: Render Free (512MB RAM, se duerme tras 15min)
- Base de datos: Neon (gratis, 3GB)

## Limitaciones
- El modelo local de palma está desactivado (`PALM_USE_LOCAL_SEGMENTATION=false`)
- La quiromancia usa Gemini Vision (cuota gratuita limitada)
- El backend se duerme tras 15min de inactividad (primer request tarda 30-60s)

## Pasos de deploy

### 1. Crear base de datos en Neon
1. Ir a https://neon.tech
2. Crear proyecto "ORATHUM"
3. Copiar `DATABASE_URL` (incluye `?sslmode=require`)

### 2. Deploy backend en Render
1. Ir a https://render.com
2. "New +" → "Web Service"
3. Conectar repositorio GitHub
4. Configurar:
   - Name: `orathum-backend`
   - Region: `Oregon` (más cercano a Argentina)
   - Branch: `main`
   - Build Command: `cd backend && pip install -r requirements.txt`
   - Start Command: `cd backend && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Instance Type: `Free`
5. Agregar variables de entorno (ver `.env.production.example`)
6. Deploy

### 3. Deploy frontend en Vercel
1. Ir a https://vercel.com
2. "Add New..." → "Project"
3. Importar repositorio
4. Configurar:
   - Framework Preset: `Vite`
   - Build Command: `npm run build`
   - Output Directory: `dist`
   - Install Command: `npm install`
5. Agregar variable de entorno:
   - `VITE_API_URL=https://orathum-backend.onrender.com`
6. Deploy

### 4. Configurar Mercado Pago
1. Ir a https://www.mercadopago.com.ar/developers
2. Crear aplicación
3. Copiar `ACCESS_TOKEN` y `PUBLIC_KEY`
4. Configurar webhook:
   - URL: `https://orathum-backend.onrender.com/api/v1/payments/webhook`
   - Eventos: `payments`
5. Copiar `WEBHOOK_SECRET`

### 5. Configurar OAuth
#### Google
1. Ir a https://console.cloud.google.com
2. Crear proyecto "ORATHUM"
3. APIs & Services → Credentials → OAuth 2.0 Client ID
4. Tipo: Web application
5. Authorized redirect URIs:
   - `https://orathum-backend.onrender.com/api/v1/auth/google/callback`
6. Copiar `CLIENT_ID` y `CLIENT_SECRET`

#### Apple
1. Ir a https://developer.apple.com
2. Certificates, Identifiers & Profiles
3. Identifiers → Services IDs → Crear `com.orathum.web`
4. Configurar "Sign in with Apple" con Return URL:
   - `https://orathum-backend.onrender.com/api/v1/auth/apple/callback`
5. Keys → Crear key con "Sign in with Apple"
6. Descargar `.p8` (una sola vez)
7. Copiar `TEAM_ID`, `KEY_ID`, contenido del `.p8`

### 6. Verificar deploy
1. Abrir `https://orathum.vercel.app`
2. Probar numerología (formulario → teaser → pago)
3. Probar quiromancia (foto → teaser → pago)
4. Probar login con Google/Apple
5. Probar pago en sandbox de Mercado Pago

## Monitoreo
- Render logs: https://dashboard.render.com
- Neon metrics: https://console.neon.tech
- Vercel analytics: https://vercel.com

## Costos
- Vercel: $0/mes
- Render Free: $0/mes (512MB RAM, 750 horas/mes)
- Neon: $0/mes (3GB storage, 1GB transferencia)
- **Total: $0/mes**

## Escalado
Si el tráfico crece:
1. Upgrade Render a Starter ($7/mes, 512MB RAM, sin sleep)
2. Upgrade Neon a Pro ($19/mes, 10GB storage)
3. O migrar a VPS argentino (~$12.000-15.000/mes)
