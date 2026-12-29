import uuid

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from ..core.auth import decode_session_token
from ..core.config import settings
from ..core.database import get_db
from ..models.order import Order
from ..models.user import User
from ..services.ai_engine import AIConfigurationError, AIService, build_ai_service


def get_guest_id(request: Request, response: Response) -> str:
    """
    Obtiene el guest_id de las cookies. Si no existe, genera uno nuevo
    y lo establece en la respuesta como cookie HttpOnly.
    """
    guest_id = request.cookies.get("guest_id")
    if not guest_id:
        guest_id = str(uuid.uuid4())
        # Cookie válida por 1 año, HttpOnly por seguridad
        response.set_cookie(
            key="guest_id",
            value=guest_id,
            httponly=True,
            max_age=31536000,
            samesite="lax"
        )
    return guest_id


def get_current_user_optional(
    request: Request,
    db: Session = Depends(get_db),
) -> User | None:
    """Devuelve el usuario autenticado según la cookie de sesión, o None."""
    token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    user_id = decode_session_token(token)
    if not user_id:
        return None
    try:
        parsed_id = uuid.UUID(user_id)
    except ValueError:
        return None
    return db.get(User, parsed_id)


def find_accessible_order(
    db: Session,
    order_id: uuid.UUID,
    guest_id: str,
    user: User | None,
) -> Order | None:
    """Busca un pedido accesible para el usuario logueado o el invitado actual."""
    order = db.get(Order, order_id)
    if order is None:
        return None
    if user is not None and order.user_id == user.id:
        return order
    if order.guest_id and order.guest_id == guest_id:
        return order

    # Fallback seguro: order DRAFT sin user_id (aún no tiene info sensible)
    if order.status.value == "draft" and order.user_id is None:
        return order

    return None


def get_ai_service() -> AIService:
    """Devuelve el orquestador de IA configurado o responde 503 si falta configuración."""
    try:
        return build_ai_service()
    except AIConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
