import logging

import pytest
from pydantic import ValidationError

from app.core.config import DEFAULT_SECRET_KEY, MIN_SECRET_KEY_BYTES, Settings

BASE_ENV = {
    "DATABASE_URL": "postgresql://postgres@localhost:5432/esoterico_mvp_test",
    "FRONTEND_URL": "http://localhost:5173",
}


def test_production_rejects_default_secret_key():
    with pytest.raises(ValidationError):
        Settings(**BASE_ENV, ENVIRONMENT="production", SECRET_KEY=DEFAULT_SECRET_KEY)


def test_production_rejects_short_secret_key():
    with pytest.raises(ValidationError):
        Settings(
            **BASE_ENV,
            ENVIRONMENT="production",
            SECRET_KEY="a" * (MIN_SECRET_KEY_BYTES - 1),
        )


def test_production_accepts_strong_secret_key():
    strong_secret = "s" * MIN_SECRET_KEY_BYTES
    configured = Settings(**BASE_ENV, ENVIRONMENT="production", SECRET_KEY=strong_secret)
    assert configured.SECRET_KEY == strong_secret


def test_development_allows_default_secret_key_with_warning(caplog):
    with caplog.at_level(logging.WARNING):
        configured = Settings(
            **BASE_ENV,
            ENVIRONMENT="development",
            SECRET_KEY=DEFAULT_SECRET_KEY,
        )

    assert configured.SECRET_KEY == DEFAULT_SECRET_KEY
    assert any("SECRET_KEY" in record.getMessage() for record in caplog.records)
