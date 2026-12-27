import enum
import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, Enum, Text, Numeric
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .base import Base


class OrderStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_PAYMENT = "pending_payment"
    PAID = "paid"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    guest_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True) # Para sesiones de invitado
    experience_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("experiences.id"))

    status: Mapped[OrderStatus] = mapped_column(
        Enum(
            OrderStatus,
            name="orderstatus",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        default=OrderStatus.DRAFT,
    )
    input_data: Mapped[dict | None] = mapped_column(JSONB, nullable=True) # URL de imagen, datos de nacimiento, etc.
    result_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_cost: Mapped[float | None] = mapped_column(Numeric(10, 4), nullable=True)

    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relaciones
    user: Mapped["User | None"] = relationship(back_populates="orders")
    experience: Mapped["Experience"] = relationship(back_populates="orders")
