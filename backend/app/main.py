from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .api import experiences, orders, payments

app = FastAPI(
    title="Esotérico MVP API",
    description="API para plataforma de experiencias esotéricas personalizadas",
    version="0.2.0"
)

# Configuración CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Vite dev server
    allow_credentials=True, # IMPORTANTE para que el frontend envíe/reciba cookies
    allow_methods=["*"],
    allow_headers=["*"],
)

# Incluir routers con prefijo /api/v1
app.include_router(experiences.router, prefix="/api/v1")
app.include_router(orders.router, prefix="/api/v1")
app.include_router(payments.router, prefix="/api/v1")

@app.get("/")
async def root():
    return {
        "message": "Esotérico MVP API",
        "status": "running",
        "version": "0.2.0"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}
