import json
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..core.database import get_db
from ..models.order import Order, OrderStatus
from ..models.experience import Experience
from ..models.user import User
from ..schemas.order import NumerologyInput, OrderCreate, OrderRead
from ..services import storage_service
from ..services.ai_engine import AIService, AIServiceError
from ..services.numerology_fallback import generate_deterministic_reading
from ..services.palm_vision_service import (
    LINE_LABELS,
    build_visual_evidence,
    compute_quality_score,
    detect_palm_lines,
    remove_unverified_line_mentions,
    validate_reading_line_evidence,
)
from ..services.numerology_service import (
    build_numerology_prompt,
    compute_and_persist,
    describe_numbers,
    numbers_from_results,
)
from ..services.teaser_service import generate_teaser, validate_numerology_ai_response
from ..services.user_context_service import append_user_context, build_user_context
from .deps import (
    find_accessible_order,
    get_ai_service,
    get_current_user_optional,
    get_guest_id,
)

router = APIRouter(prefix="/orders", tags=["Orders"])

PROCESSABLE_STATUSES = (OrderStatus.DRAFT, OrderStatus.PAID)
INVALID_NUMEROLOGY_DETAIL = (
    "Datos de entrada inválidos: se requieren full_name y birth_date (AAAA-MM-DD)."
)
IMAGE_MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
PHOTO_NOT_APT_MESSAGE = (
    "No pudimos leer tu palma con claridad. Tomá otra foto con buena luz, "
    "la mano completa visible y sin objetos encima."
)
QUALITY_WARNING_MESSAGE = "Tu foto es aceptable, pero una con mejor luz da más precisión"


def _get_accessible_order(
    db: Session,
    order_id: uuid.UUID,
    guest_id: str,
    user: User | None,
) -> Order:
    order = find_accessible_order(db, order_id, guest_id, user)
    if not order:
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


def _content_to_text(content: dict | None) -> str:
    if not isinstance(content, dict):
        return ""
    return "\n".join(str(value) for value in content.values())


def _palm_user_context(user_context: str | None, full_name: object) -> str | None:
    if not isinstance(full_name, str):
        return user_context
    cleaned = " ".join(full_name.split())
    if not cleaned:
        return user_context
    if user_context and "Nombre:" in user_context:
        return user_context
    name_context = f"[CONTEXTO USUARIO]\nNombre: {cleaned}"
    return f"{name_context}\n{user_context}" if user_context else name_context


def _build_process_response(
    order: Order,
    experience: Experience,
    content: dict,
    *,
    ai_provider: str | None = None,
    ai_attempts: list[dict] | None = None,
) -> dict:
    return {
        "order_id": str(order.id),
        "status": order.status.value,
        "result_text": order.result_text,
        "ai_cost": float(order.ai_cost) if order.ai_cost is not None else None,
        "result": content,
        "experience": _experience_payload(experience),
        "numerology_results": order.numerology_results,
        "visual_analysis": order.visual_analysis,
        "input_data": order.input_data,
        "user_context": order.user_context,
        "ai_provider": ai_provider,
        "ai_attempts": ai_attempts or [],
    }


def _quality_warning_fields(quality: dict | None) -> dict:
    if quality and quality.get("level") == "warn":
        return {"quality_warning": True, "quality_message": QUALITY_WARNING_MESSAGE}
    if quality and quality.get("level") == "ok":
        return {"quality_warning": False, "quality_message": None}
    return {}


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
    guest_id: str = Depends(get_guest_id),
    user: User | None = Depends(get_current_user_optional),
):
    """Crea un nuevo pedido en estado 'draft' vinculado al usuario o guest_id."""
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

    user_context = build_user_context(db, user) if user else None
    new_order = Order(
        user_id=user.id if user else None,
        guest_id=None if user else guest_id,
        experience_id=order_in.experience_id,
        input_data=order_in.input_data,
        user_context=user_context,
        status=OrderStatus.DRAFT,
    )

    db.add(new_order)
    db.commit()
    db.refresh(new_order)

    return {
        "order_id": str(new_order.id),
        "status": new_order.status.value,
        "guest_id": guest_id,
        "user_context": new_order.user_context,
    }


@router.post("/{order_id}/upload", response_model=OrderRead)
async def upload_order_image(
    order_id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    guest_id: str = Depends(get_guest_id),
    user: User | None = Depends(get_current_user_optional),
):
    """Sube una imagen para un pedido y guarda su ruta en input_data."""
    order = _get_accessible_order(db, order_id, guest_id, user)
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


@router.get("/{order_id}/image")
def get_order_image(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    guest_id: str = Depends(get_guest_id),
    user: User | None = Depends(get_current_user_optional),
):
    order = _get_accessible_order(db, order_id, guest_id, user)
    image_path = (order.input_data or {}).get("image_path")
    if not isinstance(image_path, str) or not image_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order image not found")

    try:
        resolved_path = storage_service.resolve_upload_path(image_path)
    except (ValueError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order image not found",
        ) from exc
    if not resolved_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order image not found")

    media_type = IMAGE_MEDIA_TYPES.get(resolved_path.suffix.lower(), "application/octet-stream")
    return FileResponse(
        path=resolved_path,
        media_type=media_type,
        headers={"Cache-Control": "private, no-store"},
    )


@router.post("/{order_id}/generate-teaser")
async def generate_order_teaser(
    order_id: uuid.UUID,
    db: Session = Depends(get_db),
    guest_id: str = Depends(get_guest_id),
    user: User | None = Depends(get_current_user_optional),
):
    """Genera un teaser gratuito para el order."""
    order = _get_accessible_order(db, order_id, guest_id, user)
    experience = order.experience
    input_data = order.input_data or {}

    if order.user_context is None and user is not None:
        order.user_context = build_user_context(db, user, exclude_order_id=order.id)
        db.commit()
    user_context = order.user_context

    teaser_input: dict | None = None
    numerology_results: dict | None = None
    quality: dict | None = None
    if experience.input_type == "text":
        parsed_input = _validate_numerology_input(order)
        numerology_results = compute_and_persist(
            order.id,
            parsed_input.full_name,
            parsed_input.birth_date,
            db,
        )
        teaser_input = parsed_input.model_dump()
    else:
        image_path = input_data.get("image_path")
        if not image_path:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Order must have an image uploaded",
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

        existing_analysis = order.visual_analysis
        if isinstance(existing_analysis, dict) and "error" not in existing_analysis:
            visual_analysis = existing_analysis
        else:
            image_mime = IMAGE_MEDIA_TYPES.get(resolved_path.suffix.lower(), "")
            image_bytes = b""
            try:
                image_bytes = resolved_path.read_bytes()
            except OSError:
                image_bytes = b""
            detection = await detect_palm_lines(image_bytes, image_mime)
            visual_analysis = detection if "error" not in detection else None
            if visual_analysis is not None:
                order.visual_analysis = visual_analysis
                db.commit()

        quality = compute_quality_score(visual_analysis)
        if quality["level"] == "reject":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "error": "photo_not_apt",
                    "score": quality["score"],
                    "reasons": quality["reasons"],
                    "message": PHOTO_NOT_APT_MESSAGE,
                },
            )

    quality_fields = _quality_warning_fields(quality)

    if order.teaser_text:
        return {
            "teaser": order.teaser_text,
            "price": experience.price,
            "currency": experience.currency,
            "experience": _experience_payload(experience),
            "user_context": user_context,
            "ai_provider": None,
            "ai_attempts": [],
            **quality_fields,
        }

    teaser_user_context = user_context
    if experience.input_type != "text":
        teaser_user_context = _palm_user_context(user_context, input_data.get("full_name"))

    try:
        teaser_result = await generate_teaser(
            input_data.get("image_path"),
            experience.slug,
            input_data=teaser_input,
            experience_name=experience.name,
            user_context=teaser_user_context,
            numerology_results=numerology_results,
        )
        teaser = teaser_result["teaser"]

        order.teaser_text = teaser
        db.commit()

        return {
            "teaser": teaser,
            "price": experience.price,
            "currency": experience.currency,
            "experience": _experience_payload(experience),
            "user_context": user_context,
            "ai_provider": teaser_result.get("ai_provider"),
            "ai_attempts": teaser_result.get("ai_attempts", []),
            **quality_fields,
        }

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
    user: User | None = Depends(get_current_user_optional),
    ai_service: AIService = Depends(get_ai_service),
):
    """Procesa el pedido con IA y guarda el resultado (imagen o texto)."""
    order = _get_accessible_order(db, order_id, guest_id, user)
    experience = order.experience

    if order.user_context is None and user is not None:
        order.user_context = build_user_context(db, user, exclude_order_id=order.id)
    user_context = order.user_context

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
        if order.numerology_results:
            numerology_results = order.numerology_results
        else:
            numerology_results = compute_and_persist(
                order.id,
                numerology_input.full_name,
                numerology_input.birth_date,
                db,
            )
        numbers = numbers_from_results(numerology_results)
        prompt = build_numerology_prompt(
            full_name=numerology_input.full_name,
            birth_date=numerology_input.birth_date,
            experience_name=experience.name,
            numbers=numbers,
        )
        prompt = append_user_context(prompt, user_context)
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

        content = ai_result["content"]
        validation = validate_numerology_ai_response(_content_to_text(content), numerology_results)
        if not validation["valid"]:
            correction = (
                f"Los números correctos son:\n{describe_numbers(numbers)}\n"
                "Usá EXCLUSIVAMENTE esos. No inventes otros."
            )
            retry_result: dict | None = None
            try:
                retry_result = await ai_service.interpret_text(
                    prompt=f"{prompt}\n\n{correction}",
                    experience_slug=experience.slug,
                )
            except AIServiceError:
                retry_result = None

            retry_content = retry_result["content"] if retry_result else None
            retry_validation = (
                validate_numerology_ai_response(_content_to_text(retry_content), numerology_results)
                if retry_content
                else None
            )
            if retry_result and retry_validation and retry_validation["valid"]:
                content = retry_content
                ai_result = retry_result
            else:
                content = generate_deterministic_reading(numbers, numerology_input.full_name)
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

        existing_analysis = order.visual_analysis
        if isinstance(existing_analysis, dict) and "error" not in existing_analysis:
            visual_analysis = existing_analysis
        else:
            image_mime = IMAGE_MEDIA_TYPES.get(resolved_path.suffix.lower(), "")
            image_bytes = b""
            try:
                image_bytes = resolved_path.read_bytes()
            except OSError:
                image_bytes = b""
            detection = await detect_palm_lines(image_bytes, image_mime)
            visual_analysis = detection if "error" not in detection else None
            if visual_analysis is not None:
                order.visual_analysis = visual_analysis
                db.commit()

        prompt = (
            f"Realiza la interpretación simbólica para la experiencia "
            f"'{experience.name}' a partir de la fotografía adjunta. "
            "Basate en los trazos visibles de la palma y no inventes líneas que la evidencia no respalde."
        )
        evidence = build_visual_evidence(visual_analysis)
        if evidence:
            prompt = f"{prompt}\n\n{evidence}"
        raw_full_name = input_data.get("full_name")
        full_name = raw_full_name.strip() if isinstance(raw_full_name, str) else ""
        if full_name:
            prompt = (
                f"{prompt}\n\nLa persona consultante se llama {full_name}. "
                "Personaliza la lectura dirigiéndote a ella por su nombre."
            )
        prompt = append_user_context(prompt, _palm_user_context(user_context, full_name))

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

        content = ai_result["content"]
        if visual_analysis is not None:
            validation = validate_reading_line_evidence(content, visual_analysis)
            if not validation["valid"]:
                mismatched_labels = ", ".join(
                    LINE_LABELS.get(key, key) for key in validation["mismatches"]
                )
                correction = (
                    f"La lectura menciona líneas que NO se identificaron con seguridad en la fotografía: "
                    f"{mismatched_labels}. Reescribí la lectura sin describirlas como presentes y mantené "
                    "solo lo respaldado por la evidencia visual."
                )
                retry_result: dict | None = None
                try:
                    retry_result = await ai_service.interpret_text(
                        prompt=f"{prompt}\n\n{correction}",
                        experience_slug=experience.slug,
                    )
                except AIServiceError:
                    retry_result = None

                if retry_result is not None:
                    retry_content = retry_result["content"]
                    retry_validation = validate_reading_line_evidence(retry_content, visual_analysis)
                    if retry_validation["valid"]:
                        content = retry_content
                    else:
                        content = remove_unverified_line_mentions(retry_content, visual_analysis)
                    ai_result = retry_result
                else:
                    content = remove_unverified_line_mentions(content, visual_analysis)

    order.result_text = json.dumps(content, ensure_ascii=False)
    order.ai_cost = ai_result["ai_cost"]
    order.status = OrderStatus.COMPLETED

    db.commit()
    db.refresh(order)

    return _build_process_response(
        order,
        experience,
        content,
        ai_provider=ai_result.get("provider"),
        ai_attempts=ai_result.get("ai_attempts", []),
    )
