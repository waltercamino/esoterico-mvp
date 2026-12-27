# Esotérico MVP - Frontend

Frontend construido con React, Vite y TypeScript.

## Requisitos

- Node.js 18+

## Instalación

1. Instalar dependencias:
   ```bash
   cd frontend
   npm install
   ```

2. Configurar variables de entorno:
   ```bash
   cp .env.example .env
   ```

3. Iniciar servidor de desarrollo:
   ```bash
   npm run dev
   ```

El servidor estará disponible en: http://localhost:5173

## Estructura

- `src/app/`: Configuración de la aplicación y rutas
- `src/features/`: Módulos por feature
- `src/shared/`: Componentes y utilidades compartidas
- `src/assets/`: Recursos estáticos
- `src/styles/`: Estilos globales

## Comandos

- `npm run dev`: Iniciar servidor de desarrollo
- `npm run build`: Construir para producción
- `npm run preview`: Previsualizar build de producción
