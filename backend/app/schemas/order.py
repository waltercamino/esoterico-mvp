from pydantic import BaseModel, ConfigDict
import uuid
from typing import Any

from ..models.order import OrderStatus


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
