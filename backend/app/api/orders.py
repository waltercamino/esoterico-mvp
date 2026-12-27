from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..core.database import get_db
from ..models.order import Order, OrderStatus
from ..models.experience import Experience
from ..schemas.order import OrderCreate
from .deps import get_guest_id

router = APIRouter(prefix="/orders", tags=["Orders"])

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_order(
    order_in: OrderCreate,
    db: Session = Depends(get_db),
    guest_id: str = Depends(get_guest_id)
):
    """Crea un nuevo pedido en estado 'draft' vinculado al guest_id."""
    # Verificar que la experiencia existe
    experience = db.scalars(
        select(Experience).where(
            Experience.id == order_in.experience_id,
            Experience.active == True,
        )
    ).first()
    if not experience:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience not found or inactive")

    new_order = Order(
        guest_id=guest_id,
        experience_id=order_in.experience_id,
        input_data=order_in.input_data,
        status=OrderStatus.DRAFT
    )

    db.add(new_order)
    db.commit()
    db.refresh(new_order)

    return {"order_id": str(new_order.id), "status": new_order.status.value, "guest_id": guest_id}
