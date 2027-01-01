# Configuración de OAuth (Google y Apple)

Esta guía documenta las credenciales necesarias para habilitar el login social real de ORATHUM.
Mientras falten credenciales en `ENVIRONMENT=development`, el backend usa cuentas mock de prueba.
En `ENVIRONMENT=production` el login mock está deshabilitado y, sin credenciales, los endpoints
`/api/v1/auth/google/login` y `/api/v1/auth/apple/login` responden `503`.

## Variables de entorno (`backend/.env`)

```dotenv
ENVIRONMENT=development
FRONTEND_URL=http://localhost:5173

GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=http://localhost:8000/api/v1/auth/google/callback

APPLE_CLIENT_ID=
APPLE_TEAM_ID=
APPLE_KEY_ID=
APPLE_PRIVATE_KEY=
APPLE_PRIVATE_KEY_PATH=
APPLE_REDIRECT_URI=http://localhost:8000/api/v1/auth/apple/callback
```

`APPLE_PRIVATE_KEY` acepta el PEM en una línea con `\n` escapados; `APPLE_PRIVATE_KEY_PATH`
apunta al archivo `.p8` descargado de Apple (se usa si `APPLE_PRIVATE_KEY` está vacío).

## Google Cloud Console

1. Ir a <https://console.cloud.google.com/> y seleccionar o crear un proyecto.
2. En **APIs & Services > OAuth consent screen**:
   - Tipo: *External* (o *Internal* si es Workspace).
   - Completar nombre de la app, email de soporte y datos de desarrollador.
   - Scopes: `openid`, `email`, `profile`.
   - En *Test users* agregar los emails que probarán antes de publicar.
3. En **APIs & Services > Credentials > Create credentials > OAuth client ID**:
   - Tipo: *Web application*.
   - **Authorized redirect URIs**:
     - Local: `http://localhost:8000/api/v1/auth/google/callback`
     - Producción: `https://<dominio-del-backend>/api/v1/auth/google/callback`
   - Copiar **Client ID** y **Client secret** a `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET`.
4. Ajustar `GOOGLE_REDIRECT_URI` para que coincida exactamente con la URI registrada.
5. El backend valida el `id_token` de Google con las claves públicas JWKS:
   firma RS256, `iss`, `aud` (= `GOOGLE_CLIENT_ID`), `exp`, `nonce` y `email_verified=true`.

## Apple Developer

Requisitos: cuenta de Apple Developer Program activa y un App ID con la capacidad
*Sign in with Apple* habilitada.

1. En <https://developer.apple.com/account> ir a **Certificates, Identifiers & Profiles**.
2. Crear o editar un **App ID** y habilitar la capability *Sign in with Apple*.
3. En **Identifiers > Services IDs**, crear un Service ID (p. ej. `com.orathum.web`).
   - Configurar *Sign in with Apple* con el dominio y la **Return URL**:
     - Local: `http://localhost:8000/api/v1/auth/apple/callback`
     - Producción: `https://<dominio-del-backend>/api/v1/auth/apple/callback`
   - El Service ID es `APPLE_CLIENT_ID`.
4. En **Keys**, crear una nueva key con *Sign in with Apple* habilitado.
   - Descargar el archivo `.p8` (se descarga una sola vez).
   - `APPLE_KEY_ID`: el ID de la key.
   - `APPLE_TEAM_ID`: el Team ID de la cuenta (esquina superior derecha del portal).
   - Guardar el `.p8` fuera del repositorio y apuntar `APPLE_PRIVATE_KEY_PATH`, o pegar su
     contenido en `APPLE_PRIVATE_KEY` con los saltos como `\n`.
5. El client secret se genera en runtime con ES256 (`iss=TEAM_ID`, `aud=https://appleid.apple.com`,
   `sub=APPLE_CLIENT_ID`). El backend verifica el `id_token` de Apple contra el JWKS:
   firma ES256, `iss`, `aud`, `exp`, `nonce`.
6. Apple usa `response_mode=form_post`, por lo que el callback llega por `POST`
   (`/api/v1/auth/apple/callback`). El `state` firmado transporta el `guest_id` para migrar
   pedidos de invitado aunque la cookie `SameSite=Lax` no viaje en el POST.

## Verificación local

- Desarrollo sin credenciales: el login usa las cuentas mock
  `prueba.google@esoterico.dev` y `prueba.apple@esoterico.dev`.
- Para probar el flujo real en local, Google acepta `http://localhost` como redirect URI.
  Apple normalmente requiere una URL HTTPS pública; usar un túnel (p. ej. ngrok o Cloudflare Tunnel)
  y registrar esa URL en el Service ID.
- En producción (`ENVIRONMENT=production`), verificar que los endpoints de login respondan `302`
  hacia el proveedor y no `dev-mock`.
