from contextlib import asynccontextmanager, suppress
import asyncio

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import auth, experiences, health, orders, payments
from .core.config import settings
from .services.ai_health import ai_health_monitor


@asynccontextmanager
async def lifespan(app: FastAPI):
    monitor_task = asyncio.create_task(ai_health_monitor())
    try:
        yield
    finally:
        monitor_task.cancel()
        with suppress(asyncio.CancelledError):
            await monitor_task


app = FastAPI(
    title="Esotérico MVP API",
    description="API para plataforma de experiencias esotéricas personalizadas",
    version="0.3.0",
    lifespan=lifespan,
)

# Configuración CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(
        dict.fromkeys([settings.FRONTEND_URL.rstrip("/"), "http://localhost:5173", "https://localhost:5173"])
    ),  # Vite dev server
    allow_credentials=True,  # IMPORTANTE para que el frontend envíe/reciba cookies
    allow_methods=["*"],
    allow_headers=["*"],
)

# Incluir routers con prefijo /api/v1
app.include_router(auth.router, prefix="/api/v1")
app.include_router(experiences.router, prefix="/api/v1")
app.include_router(orders.router, prefix="/api/v1")
app.include_router(payments.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")


@app.get("/")
async def root():
    return {
        "message": "Esotérico MVP API",
        "status": "running",
        "version": "0.3.0",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
