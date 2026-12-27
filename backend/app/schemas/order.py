from pydantic import BaseModel
import uuid
from typing import Any

class OrderCreate(BaseModel):
    experience_id: uuid.UUID
    input_data: dict[str, Any] | None = None
