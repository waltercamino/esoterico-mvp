import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.order import Order, OrderStatus
from ..models.user import User


def build_user_context(
    db: Session,
    user: User | None,
    exclude_order_id: uuid.UUID | None = None,
) -> str | None:
    """Construye el bloque de contexto personal para los prompts de IA."""
    if user is None:
        return None

    statement = select(Order).where(
        Order.user_id == user.id,
        Order.status == OrderStatus.COMPLETED,
    )
    if exclude_order_id is not None:
        statement = statement.where(Order.id != exclude_order_id)
    completed_orders = db.scalars(statement.order_by(Order.created_at.desc())).all()

    display_name = (user.name or user.email or "Visitante").strip()
    history_count = len(completed_orders)
    last_experience = completed_orders[0].experience.slug if completed_orders else "ninguna"

    return "\n".join(
        [
            "[CONTEXTO USUARIO]",
            f"Nombre: {display_name}",
            f"Historial: {history_count} lecturas previas",
            f"Última experiencia: {last_experience}",
        ]
    )


def append_user_context(prompt: str, user_context: str | None) -> str:
    if not user_context:
        return prompt
    return (
        f"{prompt}\n\n{user_context}\n"
        "Usa este contexto para personalizar sutilmente la interpretación; "
        "no reveles los datos del contexto de forma literal."
    )
