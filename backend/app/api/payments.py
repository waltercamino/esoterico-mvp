from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError
from sqlalchemy.orm import Session
import structlog

from ..core.config import settings
from ..core.database import get_db
from ..models.order import Order, OrderStatus
from ..models.payment import Payment, PaymentStatus
from ..models.user import User
from ..schemas.order import NumerologyInput
from ..services.payment_service import (
    PaymentServiceError,
    build_payment_service,
    verify_webhook_signature,
)
from .auth import limiter
from .deps import find_accessible_order, get_current_user_optional, get_guest_id

router = APIRouter(prefix="/payments", tags=["Payments"])

security_logger = structlog.get_logger("orathum.security")

MAX_INSTALLMENTS = 24


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _log_unauthorized(request: Request, status_code: int, reason: str) -> None:
    security_logger.warning(
        "unauthorized_access",
        endpoint=request.url.path,
        ip=_client_ip(request),
        status_code=status_code,
        reason=reason,
    )


def _parse_installments(payload: dict) -> int:
    raw_value = payload.get("installments", 1)
    if isinstance(raw_value, bool):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="installments must be an integer",
        )
    try:
        installments = int(raw_value)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="installments must be an integer",
        ) from exc
    if installments < 1 or installments > MAX_INSTALLMENTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"installments must be between 1 and {MAX_INSTALLMENTS}",
        )
    return installments


@router.post("/create-preference")
@limiter.limit(settings.RATE_LIMIT_PAYMENT_CREATE)
async def create_payment_preference(
    request: Request,
    order_id: uuid.UUID,
    payload: dict,
    db: Session = Depends(get_db),
    guest_id: str = Depends(get_guest_id),
    user: User | None = Depends(get_current_user_optional),
):
    """Crea una Order en Mercado Pago con la tarjeta tokenizada."""
    if user is None:
        _log_unauthorized(request, status.HTTP_401_UNAUTHORIZED, "payment_without_session")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required to process payment",
        )

    card_token = payload.get("card_token")
    payer_email = payload.get("payer_email")
    payment_method_id = payload.get("payment_method_id")
    if not card_token or not payer_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="card_token and payer_email are required",
        )
    if not isinstance(payment_method_id, str) or not payment_method_id.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="payment_method_id is required",
        )
    installments = _parse_installments(payload)

    order = find_accessible_order(db, order_id, guest_id, user)
    if not order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.user_id is None:
        order.user_id = user.id
        order.guest_id = None
    elif order.user_id != user.id:
        _log_unauthorized(request, status.HTTP_403_FORBIDDEN, "order_owned_by_other_user")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Order does not belong to current user",
        )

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
            payment_method_id=payment_method_id.strip(),
            installments=installments,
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

    security_logger.info(
        "payment_created",
        order_id=str(order.id),
        payment_id=str(payment.id),
        status=mapped_status,
        provider_payment_id=str(preference["order_id_mp"]),
        ip=_client_ip(request),
    )

    return {
        "order_id_mp": preference["order_id_mp"],
        "status": mapped_status,
        "mp_status": preference.get("status"),
        "payment_id": str(payment.id),
    }


def _extract_webhook_data_id(payload: dict, request: Request) -> str | None:
    data = payload.get("data")
    if isinstance(data, dict) and data.get("id") is not None:
        return str(data["id"])
    query_value = request.query_params.get("data.id")
    return str(query_value) if query_value else None


@router.post("/webhook")
@limiter.limit(settings.RATE_LIMIT_PAYMENT_WEBHOOK)
async def payment_webhook(request: Request, db: Session = Depends(get_db)):
    """Webhook firmado e idempotente para notificaciones de Mercado Pago."""
    try:
        payload = await request.json()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON webhook payload",
        ) from exc
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid webhook payload",
        )

    data_id = _extract_webhook_data_id(payload, request)
    if not data_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing data.id",
        )

    if not settings.MERCADOPAGO_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook verification is not configured",
        )
    if not verify_webhook_signature(
        data_id,
        request.headers.get("x-signature"),
        request.headers.get("x-request-id"),
        settings.MERCADOPAGO_WEBHOOK_SECRET,
    ):
        _log_unauthorized(request, status.HTTP_401_UNAUTHORIZED, "invalid_webhook_signature")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )

    try:
        payment_service = build_payment_service()
        result = payment_service.process_webhook(payload)
    except PaymentServiceError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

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

    provider_payment_id = str(result.get("provider_payment_id") or "").strip()
    if not provider_payment_id:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Payment provider did not return an order id",
        )
    if payment.provider_payment_id and str(payment.provider_payment_id) != provider_payment_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Notification does not match the stored payment reference",
        )

    mp_status = result["status"]
    security_logger.info(
        "webhook_received",
        order_id=str(order.id),
        status=mp_status,
        provider_payment_id=provider_payment_id,
        ip=_client_ip(request),
    )

    if payment.status == PaymentStatus.APPROVED and mp_status != "refunded":
        return {"status": "ok"}
    if payment.status == PaymentStatus.REFUNDED:
        return {"status": "ok"}

    now = datetime.utcnow()
    if mp_status == "approved":
        payment.status = PaymentStatus.APPROVED
        payment.confirmed_at = payment.confirmed_at or now
        if order.status != OrderStatus.COMPLETED:
            order.status = OrderStatus.PAID
        order.paid_at = order.paid_at or now
        if order.payment_id is None:
            order.payment_id = payment.id
    elif mp_status == "refunded":
        payment.status = PaymentStatus.REFUNDED
    elif mp_status == "rejected":
        payment.status = PaymentStatus.REJECTED
        if order.status != OrderStatus.PAID:
            order.status = OrderStatus.FAILED
    else:
        payment.status = PaymentStatus.PENDING

    payment.provider_payment_id = provider_payment_id
    payment.provider_response = payload

    db.commit()

    return {"status": "ok"}
