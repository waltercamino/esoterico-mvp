# Arquitectura de Esotérico MVP

## Visión General

Esotérico MVP es una plataforma web de experiencias personalizadas inspiradas en prácticas esotéricas y simbólicas, potenciadas mediante inteligencia artificial.

## Stack Tecnológico

- **Frontend:** React 18 + Vite + TypeScript + Tailwind CSS
- **Backend:** Python 3.12 + FastAPI
- **Base de Datos:** PostgreSQL 18.2
- **Migraciones:** Alembic
- **Arquitectura:** Monolito modular

## Principios de Diseño

1. **Acceso inmediato:** Sin fricción inicial, sesiones de invitado
2. **Autenticación moderna:** Google, Apple, enlaces mágicos
3. **Gratificación rápida:** Resultados en segundos, streaming de texto
4. **Contenido breve:** Introducciones cortas, videos ágiles
5. **Acceso abierto:** Experiencias gratuitas de descubrimiento

## Estructura del Proyecto

```
esoterico-mvp/
├── backend/          # API FastAPI
├── frontend/         # Aplicación React
├── database/         # Scripts de inicialización
└── docs/             # Documentación
```

## Decisiones Técnicas

### Monolito Modular
Elegimos un monolito modular para el MVP porque:
- Permite iteración rápida
- Reduce complejidad operativa
- Facilita debugging y testing
- Podemos migrar a microservicios después si es necesario

### Alembic para Migraciones
Usamos Alembic para gestionar cambios en la estructura de la base de datos:
- Versionado de esquemas
- Migraciones automáticas y manuales
- Rollback seguro
- Historial de cambios

### Adapter Pattern para IA y Pagos
Los proveedores externos se integran mediante adapters para:
- Facilitar el cambio de proveedor
- Permitir testing con mocks
- Preparar el sistema para expansión

### Perfil Personal Evolutivo
Los datos del usuario se almacenan con consentimiento explícito y se utilizan para enriquecer experiencias futuras.
