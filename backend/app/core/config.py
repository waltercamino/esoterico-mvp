import logging
from typing import Optional

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

DEFAULT_SECRET_KEY = "change-this-in-production"
MIN_SECRET_KEY_BYTES = 32


class Settings(BaseSettings):
    PROJECT_NAME: str = "ORATHUM"
    VERSION: str = "0.1.0"
    API_V1_STR: str = "/api/v1"

    # Database
    DATABASE_URL: str
    DATABASE_POOL_SIZE: int = 5

    # Security
    SECRET_KEY: str = DEFAULT_SECRET_KEY
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # Entorno y sesión de usuario
    ENVIRONMENT: str = "development"
    FRONTEND_URL: str = "http://localhost:5173"
    SESSION_COOKIE_NAME: str = "esoterico_session"
    SESSION_EXPIRE_DAYS: int = 30
    OAUTH_STATE_EXPIRE_SECONDS: int = 600

    # OAuth social
    GOOGLE_CLIENT_ID: str | None = None
    GOOGLE_CLIENT_SECRET: str | None = None
    GOOGLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/google/callback"
    APPLE_CLIENT_ID: str | None = None
    APPLE_TEAM_ID: str | None = None
    APPLE_KEY_ID: str | None = None
    APPLE_PRIVATE_KEY: str | None = None
    APPLE_PRIVATE_KEY_PATH: str | None = None
    APPLE_REDIRECT_URI: str = "http://localhost:8000/api/v1/auth/apple/callback"

    # AI
    AI_PROVIDER: str = "gemini"
    AI_PROVIDER_PRIORITY: str = "gemini,groq,openrouter,huggingface"
    AI_TEXT_PRIORITY: str = "groq,gemini,openrouter"
    AI_VISION_PRIORITY: str = "gemini-3.5-flash,gemini-3.5-flash-lite,openrouter"
    AI_PROVIDER_TIMEOUT_SECONDS: float = 30.0

    # Modelos específicos para visión
    GEMINI_VISION_MODEL: str = "gemini-3.5-flash"
    GEMINI_VISION_FALLBACK: str = "gemini-3.5-flash-lite"
    OPENROUTER_VISION_MODEL: str = "nvidia/nemotron-3.5-super-vl:free"

    # Groq (redacción rápida y gratis, 30 RPM)
    GROQ_API_KEY: str | None = None
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    # Gemini (principal para visión + redacción)
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str = "gemini-3.5-flash-lite"

    # OpenRouter (respaldo con modelos :free)
    OPENROUTER_API_KEY: str | None = None
    OPENROUTER_MODEL: str = "nvidia/nemotron-3.5-super-vl:free"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_SITE_URL: str = "http://localhost:5173"
    OPENROUTER_APP_NAME: str = "ORATHUM"

    # Hugging Face (respaldo para visión)
    HUGGINGFACE_API_KEY: str | None = None
    HUGGINGFACE_MODEL: str = "Qwen/Qwen3-VL-8B-Instruct"

    AI_HEALTH_TTL_SECONDS: int = 300
    AI_HEALTH_MONITOR_INTERVAL_SECONDS: int = 120

    # Segmentacion local de palma (MediaPipe + UNet ONNX)
    PALM_USE_LOCAL_SEGMENTATION: bool = True
    PALM_SEGMENTATION_MODEL_DIR: str = "models/palm"
    PALM_SEGMENTATION_MODEL_FILE: str = "student_fp16.onnx"
    PALM_LANDMARKER_FILE: str = "hand_landmarker.task"

    # Calidad mínima de la foto de palma (score 0-100)
    PALM_QUALITY_OK_THRESHOLD: int = 75
    PALM_QUALITY_WARN_THRESHOLD: int = 55

    # Retención de fotos subidas (días)
    UPLOAD_RETENTION_DAYS: int = 90

    # Rate limiting (slowapi, almacenamiento en memoria)
    RATE_LIMIT_PAYMENT_CREATE: str = "5/minute"
    RATE_LIMIT_PAYMENT_WEBHOOK: str = "30/minute"
    RATE_LIMIT_AUTH: str = "10/minute"

    # Payments
    PAYMENT_PROVIDER: Optional[str] = None

    # Mercado Pago
    MERCADOPAGO_ACCESS_TOKEN: str | None = None
    MERCADOPAGO_PUBLIC_KEY: str | None = None
    MERCADOPAGO_WEBHOOK_SECRET: str | None = None
    MERCADOPAGO_WEBHOOK_URL: str = "http://localhost:8000/api/v1/payments/webhook"
    MERCADOPAGO_SUCCESS_URL: str = "http://localhost:5173/payment/success"
    MERCADOPAGO_FAILURE_URL: str = "http://localhost:5173/payment/failure"
    MERCADOPAGO_PENDING_URL: str = "http://localhost:5173/payment/pending"

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=True,
    )

    @model_validator(mode="after")
    def _validate_secret_key(self) -> "Settings":
        environment = self.ENVIRONMENT.strip().lower()
        secret_is_default = self.SECRET_KEY == DEFAULT_SECRET_KEY
        secret_is_short = len(self.SECRET_KEY.encode("utf-8")) < MIN_SECRET_KEY_BYTES

        if environment in {"production", "prod"}:
            if secret_is_default or secret_is_short:
                raise ValueError(
                    "SECRET_KEY must be set to a non-default value of at least "
                    f"{MIN_SECRET_KEY_BYTES} bytes in production"
                )
        elif secret_is_default or secret_is_short:
            logger.warning(
                "SECRET_KEY is using an insecure value (default or shorter than %s bytes); "
                "set a strong SECRET_KEY before deploying to production",
                MIN_SECRET_KEY_BYTES,
            )
        return self


settings = Settings()