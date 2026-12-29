from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..models.order import Order, OrderStatus
from ..models.payment import Payment, PaymentStatus
from ..models.user import User
from ..schemas.order import NumerologyInput
from ..services.payment_service import PaymentServiceError, build_payment_service
from .deps import find_accessible_order, get_current_user_optional, get_guest_id

router = APIRouter(prefix="/payments", tags=["Payments"])


@router.post("/create-preference")
async def create_payment_preference(
    order_id: uuid.UUID,
    payload: dict,
    db: Session = Depends(get_db),
    guest_id: str = Depends(get_guest_id),
    user: User | None = Depends(get_current_user_optional),
):
    """Crea una Order en Mercado Pago con la tarjeta tokenizada."""
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to process payment",
        )

    card_token = payload.get("card_token")
    payer_email = payload.get("payer_email")
    if not card_token or not payer_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="card_token and payer_email are required",
        )

    order = find_accessible_order(db, order_id, guest_id, user)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.user_id is None:
        order.user_id = user.id
        order.guest_id = None
    elif order.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Order does not belong to current user")

    if order.status not in [OrderStatus.DRAFT, OrderStatus.PENDING_PAYMENT]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order status {order.status.value} is not valid for payment",
        )

    experience = order.experience
    if not experience:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Experience not found")

    input_data = order.input_data or {}
    if experience.input_type == "text":
        try:
            NumerologyInput.model_validate(input_data)
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Datos de entrada inválidos: se requieren full_name y birth_date (AAAA-MM-DD).",
            ) from exc
    elif "image_path" not in input_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order must have an image uploaded",
        )

    existing_payment = db.query(Payment).filter(Payment.order_id == order.id).first()
    if existing_payment and existing_payment.status == PaymentStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order is already paid",
        )

    try:
        payment_service = build_payment_service()
        preference = payment_service.create_preference(
            order_id=str(order.id),
            amount=float(experience.price),
            currency=experience.currency,
            description=experience.name,
            card_token=str(card_token),
            payer_email=str(payer_email),
        )
    except PaymentServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    mapped_status = preference.get("mapped_status", "pending")

    if existing_payment:
        payment = existing_payment
        payment.amount = experience.price
        payment.currency = experience.currency
        payment.provider = "mercado_pago"
        payment.provider_payment_id = preference["order_id_mp"]
    else:
        payment = Payment(
            order_id=order.id,
            amount=experience.price,
            currency=experience.currency,
            provider="mercado_pago",
            provider_payment_id=preference["order_id_mp"],
        )
        db.add(payment)
        db.flush()

    order.payment_id = payment.id

    if mapped_status == "approved":
        payment.status = PaymentStatus.APPROVED
        payment.confirmed_at = payment.confirmed_at or datetime.utcnow()
        order.status = OrderStatus.PAID
        order.paid_at = order.paid_at or datetime.utcnow()
    elif mapped_status == "rejected":
        payment.status = PaymentStatus.REJECTED
        order.status = OrderStatus.PENDING_PAYMENT
    else:
        payment.status = PaymentStatus.PENDING
        order.status = OrderStatus.PENDING_PAYMENT

    db.commit()
    db.refresh(payment)

    return {
        "order_id_mp": preference["order_id_mp"],
        "status": mapped_status,
        "mp_status": preference.get("status"),
        "payment_id": str(payment.id),
    }


@router.post("/webhook")
async def payment_webhook(request: Request, db: Session = Depends(get_db)):
    """Webhook para recibir notificaciones de Mercado Pago."""
    try:
        payload = await request.json()

        payment_service = build_payment_service()
        result = payment_service.process_webhook(payload)

        order_id = result.get("external_reference")
        if not order_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing external_reference",
            )

        try:
            order_uuid = uuid.UUID(str(order_id))
        except (ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid external_reference",
            ) from exc

        order = db.query(Order).filter(Order.id == order_uuid).first()
        if not order:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

        payment = db.query(Payment).filter(Payment.order_id == order.id).first()
        if not payment:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")

        mp_status = result["status"]
        if mp_status == "approved":
            payment.status = PaymentStatus.APPROVED
            order.status = OrderStatus.PAID
            payment.confirmed_at = payment.confirmed_at or datetime.utcnow()
            order.paid_at = order.paid_at or datetime.utcnow()
            if order.payment_id is None:
                order.payment_id = payment.id
        elif mp_status == "rejected":
            payment.status = PaymentStatus.REJECTED
            order.status = OrderStatus.FAILED
        else:
            payment.status = PaymentStatus.PENDING

        payment.provider_payment_id = result["provider_payment_id"]
        payment.provider_response = payload

        db.commit()

        return {"status": "ok"}

    except Exception as exc:
        db.rollback()
        print(f"Webhook error: {exc}")
        return {"status": "error", "detail": str(exc)}
