from pydantic import BaseModel, ConfigDict
import uuid


class ExperienceCatalogRead(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str
    input_type: str

    model_config = ConfigDict(from_attributes=True)


class ExperienceDetailRead(ExperienceCatalogRead):
    price: float
    currency: str
