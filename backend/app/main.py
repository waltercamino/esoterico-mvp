from contextlib import asynccontextmanager, suppress
import asyncio
import logging

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
import structlog

from .api import auth, experiences, health, orders, payments
from .core.config import settings
from .services.ai_health import ai_health_monitor

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
        structlog.processors.JSONRenderer(),
    ],
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    logger_factory=structlog.PrintLoggerFactory(),
    cache_logger_on_first_use=False,
)

security_logger = structlog.get_logger("orathum.security")

SECURITY_HEADERS = {
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data: https:; "
        "script-src 'self' https://sdk.mercadopago.com; style-src 'self' 'unsafe-inline'"
    ),
}


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> Response:
    security_logger.warning(
        "rate_limit_exceeded",
        endpoint=request.url.path,
        ip=_client_ip(request),
        limit=str(exc.detail),
    )
    response = JSONResponse(
        status_code=429,
        content={"detail": "Demasiadas solicitudes. Intenta nuevamente en unos segundos."},
    )
    view_rate_limit = getattr(request.state, "view_rate_limit", None)
    try:
        if view_rate_limit is not None and hasattr(request.app.state, "limiter"):
            response = request.app.state.limiter._inject_headers(response, view_rate_limit)
    except Exception:
        pass
    response.headers.setdefault("Retry-After", "60")
    return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    auth.limiter.reset()
    monitor_task = asyncio.create_task(ai_health_monitor())
    try:
        yield
    finally:
        monitor_task.cancel()
        with suppress(asyncio.CancelledError):
            await monitor_task


app = FastAPI(
    title="ORATHUM API",
    description="API de ORATHUM para experiencias simbólicas personalizadas",
    version="0.3.0",
    lifespan=lifespan,
)
app.state.limiter = auth.limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

# Configuración CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(
        dict.fromkeys(
            [
                settings.FRONTEND_URL.rstrip("/"),
                "https://orathum.vercel.app",
                "http://localhost:5173",
                "https://localhost:5173",
            ]
        )
    ),  # Vercel + Vite dev server
    allow_credentials=True,  # IMPORTANTE para que el frontend envíe/reciba cookies
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    for header, value in SECURITY_HEADERS.items():
        response.headers[header] = value
    return response


# Incluir routers con prefijo /api/v1
app.include_router(auth.router, prefix="/api/v1")
app.include_router(experiences.router, prefix="/api/v1")
app.include_router(orders.router, prefix="/api/v1")
app.include_router(payments.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1")


@app.get("/")
async def root():
    return {
        "message": "ORATHUM API",
        "status": "running",
        "version": "0.3.0",
    }


@app.get("/health")
async def health_check():
    return {"status": "healthy"}
