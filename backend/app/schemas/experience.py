from pydantic import BaseModel, ConfigDict
import uuid

class ExperienceRead(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str
    price: float
    currency: str
    input_type: str

    model_config = ConfigDict(from_attributes=True)
