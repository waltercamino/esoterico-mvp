# Guía de Desarrollo

## Requisitos

- Python 3.12+
- Node.js 18+
- PostgreSQL 14+
- Git

## Configuración Inicial

1. Clonar repositorio:
   ```bash
   git clone <repo-url>
   cd esoterico-mvp
   ```

2. Configurar backend:
   ```bash
   cd backend
   python -m venv venv
   venv\Scripts\activate  # Windows
   pip install -r requirements.txt
   cp .env.example .env
   ```

3. Configurar frontend:
   ```bash
   cd frontend
   npm install
   cp .env.example .env
   ```

4. Ejecutar migraciones de base de datos:
   ```bash
   cd backend
   alembic upgrade head
   ```

5. Ejecutar servicios:
   ```bash
   # Terminal 1 - Backend
   cd backend
   uvicorn app.main:app --reload

   # Terminal 2 - Frontend
   cd frontend
   npm run dev
   ```

## Gestión de Base de Datos con Alembic

### Crear una nueva migración:
```bash
cd backend
alembic revision --autogenerate -m "Descripción del cambio"
```

### Aplicar migraciones pendientes:
```bash
alembic upgrade head
```

### Revertir última migración:
```bash
alembic downgrade -1
```

### Ver estado actual:
```bash
alembic current
```

### Ver historial:
```bash
alembic history
```

## Convenciones de Código

### Backend (Python)
- Seguir PEP 8
- Usar type hints
- Documentar funciones y clases

### Frontend (TypeScript/React)
- Usar TypeScript estricto
- Componentes funcionales con hooks
- Nombrar componentes en PascalCase
