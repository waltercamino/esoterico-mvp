import json
import re
import secrets
import uuid
from datetime import date
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.orm import Session
import structlog

from ..core.auth import (
    build_apple_client_secret,
    create_oauth_state,
    create_session_token,
    decode_oauth_state_payload,
    is_apple_configured,
    is_production,
    sanitize_redirect,
    verify_apple_id_token,
    verify_google_id_token,
)
from ..core.config import settings
from ..core.database import get_db
from ..models.order import Order
from ..models.user import User, UserProfile
from .deps import get_current_user_optional

router = APIRouter(prefix="/auth", tags=["Auth"])

limiter = Limiter(
    key_func=get_remote_address,
    headers_enabled=False,
    retry_after="delta-seconds",
)
security_logger = structlog.get_logger("orathum.security")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _log_login_failed(provider: str, request: Request, reason: str) -> None:
    security_logger.warning(
        "login_failed",
        provider=provider,
        ip=_client_ip(request),
        reason=reason,
    )


def _log_login_success(provider: str, request: Request, user: User) -> None:
    security_logger.info(
        "login_success",
        provider=provider,
        ip=_client_ip(request),
        email=user.email,
        user_id=str(user.id),
    )

MOCK_ACCOUNTS = {
    "google": {"email": "prueba.google@esoterico.dev", "name": "Prueba Google"},
    "apple": {"email": "prueba.apple@esoterico.dev", "name": "Prueba Apple"},
}

ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class UserRead(BaseModel):
    id: uuid.UUID
    email: str | None = None
    name: str | None = None
    avatar_url: str | None = None
    auth_provider: str | None = None

    model_config = ConfigDict(from_attributes=True)


def _google_configured() -> bool:
    return bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET)


def _apple_configured() -> bool:
    return is_apple_configured()


def _dev_mock_enabled(provider: str) -> bool:
    if is_production():
        return False
    if provider == "google":
        return not _google_configured()
    if provider == "apple":
        return not _apple_configured()
    return False


def _frontend_redirect(redirect_to: str | None, error: str | None = None) -> RedirectResponse:
    target = sanitize_redirect(redirect_to)
    if error:
        separator = "&" if "?" in target else "?"
        target = f"{target}{separator}auth_error={error}"
    return RedirectResponse(f"{settings.FRONTEND_URL.rstrip('/')}{target}", status_code=302)


def _set_session_cookie(response: Response, user: User) -> None:
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=create_session_token(str(user.id)),
        httponly=True,
        max_age=settings.SESSION_EXPIRE_DAYS * 86400,
        samesite="lax",
        secure=is_production(),
        path="/",
    )


def _migrate_guest_orders(db: Session, guest_id: str | None, user: User) -> int:
    if not guest_id:
        return 0
    try:
        guest_id = str(uuid.UUID(str(guest_id)))
    except (ValueError, TypeError, AttributeError):
        return 0

    orders = db.scalars(
        select(Order).where(Order.guest_id == guest_id).order_by(Order.created_at.asc())
    ).all()
    if not orders:
        return 0

    migrated = 0
    latest_birth_date: str | None = None
    for order in orders:
        if order.user_id is not None and order.user_id != user.id:
            continue
        if order.user_id is None:
            order.user_id = user.id
            migrated += 1
        if order.guest_id is not None:
            order.guest_id = None
        input_data = order.input_data or {}
        birth_date = input_data.get("birth_date")
        if isinstance(birth_date, str) and ISO_DATE_PATTERN.match(birth_date):
            latest_birth_date = birth_date

    if latest_birth_date:
        profile = db.scalars(select(UserProfile).where(UserProfile.user_id == user.id)).first()
        if profile is None:
            profile = UserProfile(user_id=user.id)
            db.add(profile)
        if profile.birth_date is None:
            try:
                profile.birth_date = date.fromisoformat(latest_birth_date)
            except ValueError:
                pass

    if migrated:
        print(f"[auth] Migrated {migrated} guest order(s) to user {user.id}")
    return migrated


def _upsert_user_and_migrate(
    db: Session,
    *,
    provider: str,
    email: str | None,
    name: str | None,
    avatar_url: str | None = None,
    guest_id: str | None = None,
) -> User:
    normalized_email = (email or "").strip().lower()
    if not normalized_email:
        raise ValueError("OAuth provider did not return an email")

    user = db.scalars(select(User).where(User.email == normalized_email)).first()
    if user is None:
        user = User(
            email=normalized_email,
            name=name or None,
            avatar_url=avatar_url or None,
            auth_provider=provider,
        )
        db.add(user)
        db.flush()
    else:
        if name:
            user.name = name
        if avatar_url:
            user.avatar_url = avatar_url
        if not user.auth_provider:
            user.auth_provider = provider

    _migrate_guest_orders(db, guest_id, user)
    db.commit()
    db.refresh(user)
    return user


async def _exchange_google_code(code: str, nonce: str | None = None) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        token_response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
        token_response.raise_for_status()
        token_payload = token_response.json()

    id_token = token_payload.get("id_token")
    if not isinstance(id_token, str) or not id_token:
        raise ValueError("Google token response did not include id_token")

    claims = await verify_google_id_token(id_token, expected_nonce=nonce)
    return {
        "email": claims.get("email"),
        "name": claims.get("name") or claims.get("given_name"),
        "avatar_url": claims.get("picture"),
    }


async def _exchange_apple_code(code: str, nonce: str | None = None) -> dict:
    client_secret = build_apple_client_secret()
    if not client_secret:
        raise ValueError("Apple OAuth is not fully configured")

    async with httpx.AsyncClient(timeout=15.0) as client:
        token_response = await client.post(
            "https://appleid.apple.com/auth/token",
            data={
                "client_id": settings.APPLE_CLIENT_ID,
                "client_secret": client_secret,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": settings.APPLE_REDIRECT_URI,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        token_response.raise_for_status()
        payload = token_response.json()

    id_token = payload.get("id_token")
    if not isinstance(id_token, str) or not id_token:
        raise ValueError("Apple token response did not include id_token")
    claims = await verify_apple_id_token(id_token, expected_nonce=nonce)
    email = claims.get("email") or f"{claims.get('sub', 'apple-user')}@privaterelay.appleid.com"
    return {"email": email, "name": None, "avatar_url": None}


@router.get("/me", response_model=UserRead | None)
def current_user(user: User | None = Depends(get_current_user_optional)):
    return user


@router.get("/google/login")
@limiter.limit(settings.RATE_LIMIT_AUTH)
def google_login(request: Request, redirect_to: str = "/"):
    nonce = secrets.token_urlsafe(32)
    state = create_oauth_state(
        redirect_to,
        guest_id=request.cookies.get("guest_id"),
        nonce=nonce,
    )
    if _dev_mock_enabled("google"):
        query = urlencode({"code": "dev-mock", "state": state})
        return RedirectResponse(f"{settings.GOOGLE_REDIRECT_URI}?{query}", status_code=302)
    if not _google_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured",
        )
    query = urlencode(
        {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "access_type": "offline",
            "prompt": "select_account",
        }
    )
    return RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{query}", status_code=302)


@router.get("/google/callback")
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
):
    state_payload = decode_oauth_state_payload(state)
    if not state_payload:
        _log_login_failed("google", request, "invalid_state")
        return _frontend_redirect("/", "google_invalid_state")
    redirect_to = sanitize_redirect(state_payload.get("redirect_to"))
    guest_id = state_payload.get("guest_id") or request.cookies.get("guest_id")
    nonce = state_payload.get("nonce")

    if error or not code:
        _log_login_failed("google", request, "cancelled")
        return _frontend_redirect(redirect_to, "google_cancelled")

    if code == "dev-mock":
        if not _dev_mock_enabled("google"):
            _log_login_failed("google", request, "mock_disabled")
            return _frontend_redirect(redirect_to, "google_invalid_code")
        account = MOCK_ACCOUNTS["google"]
        user = _upsert_user_and_migrate(
            db,
            provider="google",
            email=account["email"],
            name=account["name"],
            guest_id=guest_id,
        )
        response = _frontend_redirect(redirect_to)
        _set_session_cookie(response, user)
        _log_login_success("google", request, user)
        return response

    try:
        profile = await _exchange_google_code(code, nonce)
        user = _upsert_user_and_migrate(
            db,
            provider="google",
            email=profile.get("email"),
            name=profile.get("name"),
            avatar_url=profile.get("avatar_url"),
            guest_id=guest_id,
        )
    except (httpx.HTTPError, ValueError) as exc:
        security_logger.warning(
            "login_failed",
            provider="google",
            ip=_client_ip(request),
            reason="token_verification_failed",
        )
        print(f"[auth] Google OAuth error: {exc}")
        return _frontend_redirect(redirect_to, "google_failed")

    response = _frontend_redirect(redirect_to)
    _set_session_cookie(response, user)
    _log_login_success("google", request, user)
    return response


@router.get("/apple/login")
@limiter.limit(settings.RATE_LIMIT_AUTH)
def apple_login(request: Request, redirect_to: str = "/"):
    nonce = secrets.token_urlsafe(32)
    state = create_oauth_state(
        redirect_to,
        guest_id=request.cookies.get("guest_id"),
        nonce=nonce,
    )
    if _dev_mock_enabled("apple"):
        query = urlencode({"code": "dev-mock", "state": state})
        return RedirectResponse(f"{settings.APPLE_REDIRECT_URI}?{query}", status_code=302)
    if not _apple_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Apple OAuth is not configured",
        )
    query = urlencode(
        {
            "client_id": settings.APPLE_CLIENT_ID,
            "redirect_uri": settings.APPLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "name email",
            "response_mode": "form_post",
            "state": state,
            "nonce": nonce,
        }
    )
    return RedirectResponse(f"https://appleid.apple.com/auth/authorize?{query}", status_code=302)


async def _handle_apple_callback(
    request: Request,
    *,
    code: str | None,
    state: str | None,
    user_payload: str | None,
    db: Session,
):
    state_payload = decode_oauth_state_payload(state)
    if not state_payload:
        _log_login_failed("apple", request, "invalid_state")
        return _frontend_redirect("/", "apple_invalid_state")
    redirect_to = sanitize_redirect(state_payload.get("redirect_to"))
    guest_id = state_payload.get("guest_id") or request.cookies.get("guest_id")
    nonce = state_payload.get("nonce")

    if not code:
        _log_login_failed("apple", request, "cancelled")
        return _frontend_redirect(redirect_to, "apple_cancelled")

    if code == "dev-mock":
        if not _dev_mock_enabled("apple"):
            _log_login_failed("apple", request, "mock_disabled")
            return _frontend_redirect(redirect_to, "apple_invalid_code")
        account = MOCK_ACCOUNTS["apple"]
        user = _upsert_user_and_migrate(
            db,
            provider="apple",
            email=account["email"],
            name=account["name"],
            guest_id=guest_id,
        )
        response = _frontend_redirect(redirect_to)
        _set_session_cookie(response, user)
        _log_login_success("apple", request, user)
        return response

    try:
        profile = await _exchange_apple_code(code, nonce)
        name: str | None = None
        if user_payload:
            try:
                parsed_user = json.loads(user_payload)
                name_parts = parsed_user.get("name") or {}
                combined_name = " ".join(
                    part for part in (name_parts.get("firstName"), name_parts.get("lastName")) if part
                ).strip()
                name = combined_name or None
            except (ValueError, AttributeError, json.JSONDecodeError):
                name = None
        user = _upsert_user_and_migrate(
            db,
            provider="apple",
            email=profile.get("email"),
            name=name,
            avatar_url=profile.get("avatar_url"),
            guest_id=guest_id,
        )
    except (httpx.HTTPError, ValueError) as exc:
        security_logger.warning(
            "login_failed",
            provider="apple",
            ip=_client_ip(request),
            reason="token_verification_failed",
        )
        print(f"[auth] Apple OAuth error: {exc}")
        return _frontend_redirect(redirect_to, "apple_failed")

    response = _frontend_redirect(redirect_to)
    _set_session_cookie(response, user)
    _log_login_success("apple", request, user)
    return response


@router.post("/apple/callback")
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def apple_callback_post(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    return await _handle_apple_callback(
        request,
        code=form.get("code"),
        state=form.get("state"),
        user_payload=form.get("user"),
        db=db,
    )


@router.get("/apple/callback")
@limiter.limit(settings.RATE_LIMIT_AUTH)
async def apple_callback_get(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    db: Session = Depends(get_db),
):
    return await _handle_apple_callback(
        request,
        code=code,
        state=state,
        user_payload=None,
        db=db,
    )


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(settings.SESSION_COOKIE_NAME, path="/")
    return {"status": "ok"}
