# Esotérico MVP - Backend

Backend construido con FastAPI y PostgreSQL.

## Requisitos

- Python 3.12+
- PostgreSQL 14+

## Instalación

1. Crear entorno virtual:
   ```bash
   cd backend
   python -m venv venv
   venv\Scripts\activate  # Windows
   ```

2. Instalar dependencias:
   ```bash
   pip install -r requirements.txt
   ```

3. Configurar variables de entorno:
   ```bash
   cp .env.example .env
   # Editar .env si es necesario
   ```

4. Inicializar Alembic (si no está inicializado):
   ```bash
   alembic init alembic
   ```

5. Ejecutar migraciones:
   ```bash
   alembic upgrade head
   ```

6. Iniciar servidor:
   ```bash
   uvicorn app.main:app --reload
   ```

El servidor estará disponible en: http://localhost:8000

## Endpoints Base

- `GET /`: Información de la API
- `GET /health`: Health check

## Migraciones de Base de Datos

Usamos Alembic para gestionar cambios en la estructura de la base de datos.

### Crear una nueva migración:
```bash
alembic revision --autogenerate -m "Descripción del cambio"
```

### Aplicar migraciones:
```bash
alembic upgrade head
```

### Revertir última migración:
```bash
alembic downgrade -1
```

### Ver historial de migraciones:
```bash
alembic history
```

## Estructura

- `app/`: Código fuente principal
  - `core/`: Configuración y dependencias
  - `models/`: Modelos SQLAlchemy
  - `schemas/`: Schemas Pydantic
  - `api/`: Endpoints
  - `services/`: Lógica de negocio
  - `repositories/`: Acceso a datos
- `tests/`: Tests
- `alembic/`: Migraciones de base de datos
