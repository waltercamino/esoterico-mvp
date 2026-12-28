from pydantic import BaseModel, ConfigDict, Field
import uuid
from typing import Any

from ..models.order import OrderStatus


class NumerologyInput(BaseModel):
    """Datos de entrada para la experiencia de Numerología."""

    birth_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")  # formato YYYY-MM-DD
    full_name: str = Field(min_length=2)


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
