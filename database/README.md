# Configuración de Base de Datos de ORATHUM

## Requisitos

- PostgreSQL 14+

## Estado Actual

- Base de datos: `esoterico_mvp`
- Usuario: `postgres` (sin contraseña en desarrollo local)
- URL de conexión: `postgresql://postgres@localhost:5432/esoterico_mvp`

## Inicialización

La base de datos ya fue creada manualmente en pgAdmin.

Las tablas se crearán mediante migraciones de Alembic desde el backend.

## Migraciones

Para ejecutar migraciones:

```bash
cd backend
alembic upgrade head
```

Para crear una nueva migración:

```bash
alembic revision --autogenerate -m "Descripción del cambio"
```

## Estructura

La estructura de tablas se gestionará mediante migraciones de Alembic.
No crear tablas manualmente.
