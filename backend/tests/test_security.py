import asyncio
import io
import uuid

from fastapi import UploadFile
from structlog.testing import capture_logs

from app.api import payments as payments_api
from app.core.auth import create_session_token
from app.core.config import settings
from app.models.experience import Experience
from app.models.order import Order, OrderStatus
from app.models.user import User
from app.services import storage_service


class FakePaymentService:
    def __init__(self, *, create_result: dict | None = None):
        self.create_result = create_result or {
            "order_id_mp": "mp-pending",
            "status": "pending",
            "mapped_status": "pending",
        }
        self.create_calls: list[dict] = []

    def create_preference(self, **kwargs) -> dict:
        self.create_calls.append(kwargs)
        return self.create_result


def _create_user(db, email: str = "buyer@example.com") -> User:
    user = User(email=email, name="Buyer", auth_provider="google")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def _create_experience(db) -> Experience:
    experience = Experience(
        slug=f"lectura-{uuid.uuid4().hex[:8]}",
        name="Lectura de Manos",
        description="Lectura simbólica de la palma",
        price=1200,
        currency="ARS",
        input_type="image",
        active=True,
    )
    db.add(experience)
    db.commit()
    db.refresh(experience)
    return experience


def _create_order(
    db,
    experience: Experience,
    *,
    user: User | None = None,
    guest_id: str | None = None,
    status: OrderStatus = OrderStatus.DRAFT,
    input_data: dict | None = None,
) -> Order:
    order = Order(
        user_id=user.id if user else None,
        guest_id=guest_id,
        experience_id=experience.id,
        status=status,
        input_data={"image_path": "uploads/guest/hand.png"} if input_data is None else input_data,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _login(client, db, email: str = "buyer@example.com") -> User:
    user = _create_user(db, email)
    client.cookies.set(settings.SESSION_COOKIE_NAME, create_session_token(str(user.id)))
    return user


def _create_payload() -> dict:
    return {
        "card_token": "card-token-secret",
        "payer_email": "buyer@example.com",
        "payment_method_id": "visa",
        "installments": 1,
    }


def _patch_payment_service(monkeypatch) -> FakePaymentService:
    fake = FakePaymentService()
    monkeypatch.setattr(payments_api, "build_payment_service", lambda: fake)
    return fake


# --- T18: rate limiting ------------------------------------------------------------


def test_create_preference_rate_limit_returns_429_with_retry_after_and_logs(
    client, db_session, monkeypatch
):
    user = _login(client, db_session)
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=user)
    _patch_payment_service(monkeypatch)

    with capture_logs() as logs:
        responses = [
            client.post(
                f"/api/v1/payments/create-preference?order_id={order.id}",
                json=_create_payload(),
            )
            for _ in range(6)
        ]

    assert [response.status_code for response in responses[:5]] == [200] * 5
    limited = responses[5]
    assert limited.status_code == 429
    assert limited.headers.get("Retry-After")
    assert any(event.get("event") == "rate_limit_exceeded" for event in logs)


def test_auth_login_rate_limit_returns_429(client):
    responses = [
        client.get("/api/v1/auth/google/login", follow_redirects=False)
        for _ in range(11)
    ]

    assert all(response.status_code != 429 for response in responses[:10])
    limited = responses[10]
    assert limited.status_code == 429
    assert limited.headers.get("Retry-After")


def test_webhook_rate_limit_returns_429(client):
    responses = [
        client.post("/api/v1/payments/webhook", json={"data": {}})
        for _ in range(31)
    ]

    assert [response.status_code for response in responses[:30]] == [400] * 30
    assert responses[30].status_code == 429


# --- T17: security headers ---------------------------------------------------------


def test_health_includes_all_security_headers(client):
    response = client.get("/health")

    assert response.status_code == 200
    expected_headers = {
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
        "X-Frame-Options": "DENY",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    }
    for header, value in expected_headers.items():
        assert response.headers.get(header) == value
    csp = response.headers.get("Content-Security-Policy", "")
    assert "default-src 'self'" in csp
    assert "script-src 'self' https://sdk.mercadopago.com" in csp


# --- T18: upload validation --------------------------------------------------------


def test_upload_rejects_text_bytes_with_image_content_type(client, db_session):
    experience = _create_experience(db_session)
    guest_id = str(uuid.uuid4())
    order = _create_order(db_session, experience, guest_id=guest_id)

    response = client.post(
        f"/api/v1/orders/{order.id}/upload",
        files={"file": ("hand.jpg", b"this is not an image", "image/jpeg")},
        cookies={"guest_id": guest_id},
    )

    assert response.status_code == 400
    assert "not a valid" in response.json()["detail"]


def test_upload_rejects_files_over_10mb(client, db_session):
    experience = _create_experience(db_session)
    guest_id = str(uuid.uuid4())
    order = _create_order(db_session, experience, guest_id=guest_id)
    oversized = b"\xff\xd8\xff" + b"0" * storage_service.MAX_FILE_SIZE

    response = client.post(
        f"/api/v1/orders/{order.id}/upload",
        files={"file": ("big.jpg", oversized, "image/jpeg")},
        cookies={"guest_id": guest_id},
    )

    assert response.status_code == 400
    assert "10MB" in response.json()["detail"]


def test_upload_sanitizes_traversal_filename(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "BASE_DIR", tmp_path)
    monkeypatch.setattr(storage_service, "UPLOAD_DIR", tmp_path / "uploads")
    guest_id = str(uuid.uuid4())
    upload = UploadFile(
        filename="../../etc/passwd.jpg",
        file=io.BytesIO(b"\xff\xd8\xff\xe0" + b"jpegdata"),
        headers={"content-type": "image/jpeg"},
    )

    relative_path = asyncio.run(storage_service.save_upload_file(upload, guest_id))

    assert relative_path.startswith(f"uploads/{guest_id}/")
    assert ".." not in relative_path
    assert "etc" not in relative_path
    assert relative_path.endswith("_passwd.jpg")
    saved = tmp_path / relative_path
    assert saved.is_file()
    assert saved.resolve().is_relative_to((tmp_path / "uploads").resolve())


# --- T19: security logging ---------------------------------------------------------


def test_failed_login_logs_event_without_sensitive_data(client):
    with capture_logs() as logs:
        response = client.get(
            "/api/v1/auth/google/callback?state=invalid",
            follow_redirects=False,
        )

    assert response.status_code == 302
    failed = [event for event in logs if event.get("event") == "login_failed"]
    assert failed
    assert failed[0]["provider"] == "google"
    assert failed[0]["reason"] == "invalid_state"
    assert failed[0]["ip"]
    assert "token" not in failed[0]


def test_payment_created_logs_event_without_card_token(client, db_session, monkeypatch):
    user = _login(client, db_session)
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=user)
    _patch_payment_service(monkeypatch)

    with capture_logs() as logs:
        response = client.post(
            f"/api/v1/payments/create-preference?order_id={order.id}",
            json=_create_payload(),
        )

    assert response.status_code == 200
    created = [event for event in logs if event.get("event") == "payment_created"]
    assert created
    assert created[0]["order_id"] == str(order.id)
    assert created[0]["status"] == "pending"
    assert created[0]["ip"]
    assert "card_token" not in created[0]
    assert "card-token-secret" not in str(created[0])


def test_invalid_webhook_signature_logs_unauthorized_access(
    client, db_session, monkeypatch
):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", "webhook-test-secret")

    with capture_logs() as logs:
        response = client.post(
            "/api/v1/payments/webhook",
            json={"data": {"id": "mp-order-123"}},
            headers={"x-signature": "ts=1,v1=invalid", "x-request-id": "req-1"},
        )

    assert response.status_code == 401
    unauthorized = [event for event in logs if event.get("event") == "unauthorized_access"]
    assert unauthorized
    assert unauthorized[0]["status_code"] == 401
    assert unauthorized[0]["endpoint"] == "/api/v1/payments/webhook"
    assert unauthorized[0]["ip"]
