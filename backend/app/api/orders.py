import json
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..models.order import Order, OrderStatus
from ..models.experience import Experience
from ..schemas.order import NumerologyInput, OrderCreate, OrderRead
from ..services import storage_service
from ..services.ai_engine import AIService, AIServiceError
from ..services.numerology_service import build_numerology_prompt
from ..services.teaser_service import generate_teaser
from .deps import get_ai_service, get_guest_id

router = APIRouter(prefix="/orders", tags=["Orders"])

PROCESSABLE_STATUSES = (OrderStatus.DRAFT, OrderStatus.PAID)
INVALID_NUMEROLOGY_DETAIL = (
    "Datos de entrada inválidos: se requieren full_name y birth_date (AAAA-MM-DD)."
)


def _get_order_for_guest(db: Session, order_id: uuid.UUID, guest_id: str) -> Order:
    order = db.get(Order, order_id)
    if not order or order.guest_id != guest_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


def _experience_payload(experience: Experience) -> dict:
    return {
        "slug": experience.slug,
        "name": experience.name,
        "input_type": experience.input_type,
    }


def _parse_result_text(result_text: str | None) -> dict:
    if not result_text:
        return {}
    try:
        parsed = json.loads(result_text)
    except json.JSONDecodeError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _build_process_response(order: Order, experience: Experience, content: dict) -> dict:
    return {
        "order_id": str(order.id),
        "status": order.status.value,
        "result_text": order.result_text,
        "ai_cost": float(order.ai_cost) if order.ai_cost is not None else None,
        "result": content,
        "experience": _experience_payload(experience),
    }


def _validate_numerology_input(order: Order) -> NumerologyInput:
    try:
        return NumerologyInput.model_validate(order.input_data or {})
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=INVALID_NUMEROLOGY_DETAIL,
        ) from exc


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

    if experience.input_type == "text":
        try:
            NumerologyInput.model_validate(order_in.input_data or {})
        except ValidationError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=INVALID_NUMEROLOGY_DETAIL,
            ) from exc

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


@router.post("/{order_id}/upload", response_model=OrderRead)
async def upload_order_image(
    order_id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    guest_id: str = Depends(get_guest_id),
):
    """Sube una imagen para un pedido y guarda su ruta en input_data."""
    order = _get_order_for_guest(db, order_id, guest_id)
    if order.status not in PROCESSABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot upload image for an order in status '{order.status.value}'",
        )

    image_path = await storage_service.save_upload_file(file, guest_id)

    user_input = dict(order.input_data or {})
    user_input["image_path"] = image_path
    order.input_data = user_input

    db.commit()
    db.refresh(order)
    return order


@router.post("/{order_id}/generate-teaser")
async def generate_order_teaser(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    guest_id: str = Depends(get_guest_id),
):
    """Genera un teaser gratuito para el order."""
    order = _get_order_for_guest(db, order_id, guest_id)
    experience = order.experience
    input_data = order.input_data or {}

    teaser_input: dict | None = None
    if experience.input_type == "text":
        parsed_input = _validate_numerology_input(order)
        teaser_input = parsed_input.model_dump()
    elif "image_path" not in input_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Order must have an image uploaded",
        )

    if order.teaser_text:
        return {"teaser": order.teaser_text, "experience": _experience_payload(experience)}

    try:
        teaser = await generate_teaser(
            input_data.get("image_path"),
            experience.slug,
            input_data=teaser_input,
            experience_name=experience.name,
        )

        order.teaser_text = teaser
        db.commit()

        return {"teaser": teaser, "experience": _experience_payload(experience)}

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error generating teaser: {exc}",
        ) from exc


@router.post("/{order_id}/process")
async def process_order(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    guest_id: str = Depends(get_guest_id),
    ai_service: AIService = Depends(get_ai_service),
):
    """Procesa el pedido con IA y guarda el resultado (imagen o texto)."""
    order = _get_order_for_guest(db, order_id, guest_id)
    experience = order.experience

    if order.status == OrderStatus.COMPLETED and order.result_text:
        return _build_process_response(order, experience, _parse_result_text(order.result_text))

    if order.status != OrderStatus.PAID:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order must be paid before processing the full result",
        )

    input_data = order.input_data or {}

    if experience.input_type == "text":
        numerology_input = _validate_numerology_input(order)
        prompt = build_numerology_prompt(
            full_name=numerology_input.full_name,
            birth_date=numerology_input.birth_date,
            experience_name=experience.name,
        )
        try:
            ai_result = await ai_service.interpret_text(
                prompt=prompt,
                experience_slug=experience.slug,
            )
        except AIServiceError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc
    else:
        image_path = input_data.get("image_path")
        if not image_path:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Order has no image_path in input_data. Upload an image first.",
            )

        try:
            resolved_path = storage_service.resolve_upload_path(str(image_path))
        except (ValueError, OSError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid image_path in order input_data",
            ) from exc
        if not resolved_path.is_file():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded image file not found",
            )

        prompt = (
            f"Realiza la interpretación simbólica para la experiencia "
            f"'{experience.name}' a partir de la fotografía adjunta."
        )

        try:
            ai_result = await ai_service.interpret_image(
                image_path=str(image_path),
                prompt=prompt,
                experience_slug=experience.slug,
            )
        except AIServiceError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc

    content = ai_result["content"]
    order.result_text = json.dumps(content, ensure_ascii=False)
    order.ai_cost = ai_result["ai_cost"]
    order.status = OrderStatus.COMPLETED

    db.commit()
    db.refresh(order)

    return _build_process_response(order, experience, content)
