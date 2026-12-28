from datetime import date
import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..models.order import OrderStatus


class NumerologyInput(BaseModel):
    """Datos de entrada para la experiencia de Numerología."""

    birth_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")  # formato YYYY-MM-DD
    full_name: str = Field(min_length=2)

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if len(cleaned) < 2:
            raise ValueError("full_name must contain at least 2 characters")
        return cleaned

    @field_validator("birth_date")
    @classmethod
    def validate_birth_date(cls, value: str) -> str:
        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("birth_date must be a valid date in YYYY-MM-DD format") from exc
        if parsed > date.today():
            raise ValueError("birth_date cannot be in the future")
        return value


class OrderCreate(BaseModel):
    experience_id: uuid.UUID
    input_data: dict[str, Any] | None = None


class OrderRead(BaseModel):
    id: uuid.UUID
    experience_id: uuid.UUID
    status: OrderStatus
    input_data: dict[str, Any] | None = None
    result_text: str | None = None
    teaser_text: str | None = None
    ai_cost: float | None = None
    payment_id: uuid.UUID | None = None

    model_config = ConfigDict(from_attributes=True)
