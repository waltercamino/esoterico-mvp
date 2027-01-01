import hashlib
import hmac
import os
import time
import uuid
from datetime import datetime, timezone

import pytest

from app.api import payments as payments_api
from app.api.deps import get_ai_service
from app.core.auth import create_session_token
from app.core.config import settings
from app.core.database import get_db
from app.main import app
from app.models.experience import Experience
from app.models.order import Order, OrderStatus
from app.models.payment import Payment, PaymentStatus
from app.models.user import User
from app.services import payment_service, storage_service
from app.services.payment_service import (
    MercadoPagoService,
    PaymentServiceError,
    map_order_status,
    verify_webhook_signature,
)

WEBHOOK_SECRET = "webhook-test-secret"


class FakePaymentService:
    def __init__(
        self,
        *,
        create_result: dict | None = None,
        webhook_result: dict | None = None,
        create_error: Exception | None = None,
        webhook_error: Exception | None = None,
    ):
        self.create_result = create_result
        self.webhook_result = webhook_result
        self.create_error = create_error
        self.webhook_error = webhook_error
        self.create_calls: list[dict] = []
        self.webhook_calls: list[dict] = []

    def create_preference(self, **kwargs) -> dict:
        self.create_calls.append(kwargs)
        if self.create_error:
            raise self.create_error
        return self.create_result

    def process_webhook(self, payload: dict) -> dict:
        self.webhook_calls.append(payload)
        if self.webhook_error:
            raise self.webhook_error
        return self.webhook_result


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
) -> Order:
    order = Order(
        user_id=user.id if user else None,
        guest_id=guest_id,
        experience_id=experience.id,
        status=status,
        input_data={"image_path": "uploads/guest/hand.png"},
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def _create_payment(
    db,
    order: Order,
    *,
    status: PaymentStatus = PaymentStatus.PENDING,
    provider_payment_id: str = "mp-order-123",
) -> Payment:
    payment = Payment(
        order_id=order.id,
        amount=1200,
        currency="ARS",
        provider="mercado_pago",
        provider_payment_id=provider_payment_id,
        status=status,
    )
    db.add(payment)
    db.flush()
    order.payment_id = payment.id
    db.commit()
    db.refresh(payment)
    db.refresh(order)
    return payment


def _login(client, db, email: str = "buyer@example.com") -> User:
    user = _create_user(db, email)
    client.cookies.set(settings.SESSION_COOKIE_NAME, create_session_token(str(user.id)))
    return user


def _signed_headers(
    data_id: str,
    *,
    secret: str = WEBHOOK_SECRET,
    ts: str = "1700000000",
    request_id: str = "req-1",
) -> dict:
    manifest = f"id:{data_id};request-id:{request_id};ts:{ts};"
    signature = hmac.new(secret.encode("utf-8"), manifest.encode("utf-8"), hashlib.sha256).hexdigest()
    return {
        "x-signature": f"ts={ts},v1={signature}",
        "x-request-id": request_id,
    }


def _patch_service(monkeypatch, fake: FakePaymentService) -> FakePaymentService:
    monkeypatch.setattr(payments_api, "build_payment_service", lambda: fake)
    return fake


class _FakeHTTPResponse:
    def __init__(self, payload: dict, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self) -> dict:
        return self._payload


# --- T7: create_preference payload ------------------------------------------------


def test_create_preference_payload_includes_urls_and_payment_method(monkeypatch):
    captured: dict = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        captured["url"] = url
        captured["json"] = json
        captured["headers"] = headers
        return _FakeHTTPResponse({"id": "mp-order-1", "status": "processed"})

    monkeypatch.setattr(payment_service.httpx, "post", fake_post)
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_URL", "https://api.example.com/webhook")
    monkeypatch.setattr(settings, "MERCADOPAGO_SUCCESS_URL", "https://app.example.com/success")
    monkeypatch.setattr(settings, "MERCADOPAGO_FAILURE_URL", "https://app.example.com/failure")
    monkeypatch.setattr(settings, "MERCADOPAGO_PENDING_URL", "https://app.example.com/pending")

    service = MercadoPagoService("test-token")
    result = service.create_preference(
        order_id="order-1",
        amount=1200.0,
        currency="ARS",
        description="Lectura de Manos",
        card_token="card-token-1",
        payer_email="buyer@example.com",
        payment_method_id="visa",
        installments=3,
    )

    payload = captured["json"]
    assert payload["external_reference"] == "order-1"
    assert payload["notification_url"] == "https://api.example.com/webhook"
    assert payload["back_urls"] == {
        "success": "https://app.example.com/success",
        "failure": "https://app.example.com/failure",
        "pending": "https://app.example.com/pending",
    }
    payment_method = payload["transactions"]["payments"][0]["payment_method"]
    assert payment_method["id"] == "visa"
    assert payment_method["token"] == "card-token-1"
    assert payment_method["installments"] == 3
    assert captured["headers"]["X-Idempotency-Key"]
    assert result == {
        "order_id_mp": "mp-order-1",
        "status": "processed",
        "mapped_status": "approved",
    }


def test_map_order_status_handles_refund_and_expired():
    assert map_order_status("refunded") == "refunded"
    assert map_order_status("charged_back") == "refunded"
    assert map_order_status("expired") == "rejected"


# --- T8: webhook signature --------------------------------------------------------


def test_verify_webhook_signature_valid_and_invalid():
    headers = _signed_headers("12345")
    signature = headers["x-signature"]
    assert verify_webhook_signature("12345", signature, "req-1", WEBHOOK_SECRET) is True
    assert verify_webhook_signature("12345", signature, "req-1", "other-secret") is False
    assert verify_webhook_signature("99999", signature, "req-1", WEBHOOK_SECRET) is False
    assert verify_webhook_signature("12345", signature, "req-2", WEBHOOK_SECRET) is False
    assert verify_webhook_signature("12345", None, "req-1", WEBHOOK_SECRET) is False
    assert verify_webhook_signature("12345", "ts=1,foo=bar", "req-1", WEBHOOK_SECRET) is False
    assert verify_webhook_signature("12345", signature, "req-1", None) is False


def test_webhook_rejects_missing_signature_without_touching_db(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    user = _create_user(db_session)
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=user, status=OrderStatus.PENDING_PAYMENT)
    payment = _create_payment(db_session, order)
    fake = _patch_service(monkeypatch, FakePaymentService(webhook_result={}))

    response = client.post("/api/v1/payments/webhook", json={"data": {"id": "mp-order-123"}})

    assert response.status_code == 401
    db_session.refresh(payment)
    db_session.refresh(order)
    assert payment.status == PaymentStatus.PENDING
    assert order.status == OrderStatus.PENDING_PAYMENT
    assert fake.webhook_calls == []


def test_webhook_rejects_tampered_signature(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    fake = _patch_service(monkeypatch, FakePaymentService(webhook_result={}))
    headers = _signed_headers("mp-order-123")
    headers["x-signature"] = headers["x-signature"].replace("v1=", "v1=deadbeef")

    response = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}},
        headers=headers,
    )

    assert response.status_code == 401
    assert fake.webhook_calls == []


def test_webhook_without_secret_configured_returns_503(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", None)
    _patch_service(monkeypatch, FakePaymentService(webhook_result={}))
    headers = _signed_headers("mp-order-123")

    response = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}},
        headers=headers,
    )

    assert response.status_code == 503


# --- T9/T10: webhook processing and HTTP codes ------------------------------------


def _webhook_setup(db):
    user = _create_user(db)
    experience = _create_experience(db)
    order = _create_order(db, experience, user=user, status=OrderStatus.PENDING_PAYMENT)
    payment = _create_payment(db, order)
    return user, order, payment


def test_webhook_approved_updates_payment_and_order(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    _, order, payment = _webhook_setup(db_session)
    fake = _patch_service(
        monkeypatch,
        FakePaymentService(
            webhook_result={
                "status": "approved",
                "provider_payment_id": "mp-order-123",
                "external_reference": str(order.id),
            }
        ),
    )
    payload = {"type": "order", "data": {"id": "mp-order-123"}}

    response = client.post(
        "/api/v1/payments/webhook",
        json=payload,
        headers=_signed_headers("mp-order-123"),
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert fake.webhook_calls == [payload]
    db_session.refresh(payment)
    db_session.refresh(order)
    assert payment.status == PaymentStatus.APPROVED
    assert payment.confirmed_at is not None
    assert payment.provider_payment_id == "mp-order-123"
    assert payment.provider_response == payload
    assert order.status == OrderStatus.PAID
    assert order.paid_at is not None
    assert order.payment_id == payment.id


def test_webhook_rejected_marks_payment_rejected(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    _, order, payment = _webhook_setup(db_session)
    _patch_service(
        monkeypatch,
        FakePaymentService(
            webhook_result={
                "status": "rejected",
                "provider_payment_id": "mp-order-123",
                "external_reference": str(order.id),
            }
        ),
    )

    response = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}},
        headers=_signed_headers("mp-order-123"),
    )

    assert response.status_code == 200
    db_session.refresh(payment)
    db_session.refresh(order)
    assert payment.status == PaymentStatus.REJECTED
    assert order.status == OrderStatus.FAILED


def test_webhook_pending_does_not_grant_process_access(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    user, order, payment = _webhook_setup(db_session)
    _patch_service(
        monkeypatch,
        FakePaymentService(
            webhook_result={
                "status": "pending",
                "provider_payment_id": "mp-order-123",
                "external_reference": str(order.id),
            }
        ),
    )
    client.cookies.set(settings.SESSION_COOKIE_NAME, create_session_token(str(user.id)))

    response = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}},
        headers=_signed_headers("mp-order-123"),
    )
    assert response.status_code == 200
    db_session.refresh(payment)
    assert payment.status == PaymentStatus.PENDING

    app.dependency_overrides[get_ai_service] = lambda: object()
    try:
        process = client.post(f"/api/v1/orders/{order.id}/process")
    finally:
        app.dependency_overrides.pop(get_ai_service, None)
    assert process.status_code == 409


def test_webhook_approved_is_idempotent(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    _, order, payment = _webhook_setup(db_session)
    fake = _patch_service(
        monkeypatch,
        FakePaymentService(
            webhook_result={
                "status": "approved",
                "provider_payment_id": "mp-order-123",
                "external_reference": str(order.id),
            }
        ),
    )

    first = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}, "marker": "first"},
        headers=_signed_headers("mp-order-123"),
    )
    assert first.status_code == 200

    old_timestamp = datetime(2024, 1, 1)
    db_session.refresh(payment)
    db_session.refresh(order)
    payment.confirmed_at = old_timestamp
    order.paid_at = old_timestamp
    db_session.commit()

    second = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}, "marker": "second"},
        headers=_signed_headers("mp-order-123", ts="1700000001"),
    )

    assert second.status_code == 200
    db_session.refresh(payment)
    db_session.refresh(order)
    assert payment.confirmed_at == old_timestamp
    assert order.paid_at == old_timestamp
    assert payment.status == PaymentStatus.APPROVED
    assert order.status == OrderStatus.PAID
    assert len(fake.webhook_calls) == 2


def test_webhook_approved_then_pending_keeps_order_paid(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    _, order, payment = _webhook_setup(db_session)
    fake = FakePaymentService(
        webhook_result={
            "status": "approved",
            "provider_payment_id": "mp-order-123",
            "external_reference": str(order.id),
        }
    )
    _patch_service(monkeypatch, fake)

    approved = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}},
        headers=_signed_headers("mp-order-123"),
    )
    assert approved.status_code == 200

    fake.webhook_result = {
        "status": "pending",
        "provider_payment_id": "mp-order-123",
        "external_reference": str(order.id),
    }
    late = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}},
        headers=_signed_headers("mp-order-123", ts="1700000001"),
    )

    assert late.status_code == 200
    db_session.refresh(payment)
    db_session.refresh(order)
    assert payment.status == PaymentStatus.APPROVED
    assert order.status == OrderStatus.PAID


def test_webhook_rejects_mismatched_provider_payment_id(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    _, order, payment = _webhook_setup(db_session)
    _patch_service(
        monkeypatch,
        FakePaymentService(
            webhook_result={
                "status": "approved",
                "provider_payment_id": "other-order",
                "external_reference": str(order.id),
            }
        ),
    )

    response = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}},
        headers=_signed_headers("mp-order-123"),
    )

    assert response.status_code == 409
    db_session.refresh(payment)
    db_session.refresh(order)
    assert payment.status == PaymentStatus.PENDING
    assert order.status == OrderStatus.PENDING_PAYMENT


@pytest.mark.parametrize(
    ("payload", "expected_status"),
    [
        ({"data": {}}, 400),
        ({"data": {"id": "mp-order-123"}}, 400),
    ],
)
def test_webhook_validation_errors_return_400(client, monkeypatch, payload, expected_status):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    _patch_service(monkeypatch, FakePaymentService(webhook_result={}))
    headers = _signed_headers("mp-order-123")
    if payload.get("data", {}).get("id"):
        _patch_service(
            monkeypatch,
            FakePaymentService(
                webhook_result={
                    "status": "approved",
                    "provider_payment_id": "mp-order-123",
                    "external_reference": "not-a-uuid",
                }
            ),
        )

    response = client.post("/api/v1/payments/webhook", json=payload, headers=headers)

    assert response.status_code == expected_status


def test_webhook_invalid_json_returns_400(client, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    response = client.post(
        "/api/v1/payments/webhook",
        content="not-json",
        headers={"Content-Type": "application/json", **_signed_headers("mp-order-123")},
    )
    assert response.status_code == 400


def test_webhook_unknown_order_returns_404(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    _patch_service(
        monkeypatch,
        FakePaymentService(
            webhook_result={
                "status": "approved",
                "provider_payment_id": "mp-order-123",
                "external_reference": str(uuid.uuid4()),
            }
        ),
    )
    response = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}},
        headers=_signed_headers("mp-order-123"),
    )
    assert response.status_code == 404


def test_webhook_provider_error_returns_503(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "MERCADOPAGO_WEBHOOK_SECRET", WEBHOOK_SECRET)
    _patch_service(
        monkeypatch,
        FakePaymentService(webhook_error=PaymentServiceError("MP unavailable")),
    )
    response = client.post(
        "/api/v1/payments/webhook",
        json={"data": {"id": "mp-order-123"}},
        headers=_signed_headers("mp-order-123"),
    )
    assert response.status_code == 503
    assert "MP unavailable" in response.json()["detail"]


# --- T11: create-preference endpoints ---------------------------------------------


def _create_payload(**overrides) -> dict:
    payload = {
        "card_token": "card-token-1",
        "payer_email": "buyer@example.com",
        "payment_method_id": "visa",
        "installments": 1,
    }
    payload.update(overrides)
    return payload


def test_create_preference_approved_updates_payment_and_order(client, db_session, monkeypatch):
    user = _login(client, db_session)
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=user, status=OrderStatus.DRAFT)
    fake = _patch_service(
        monkeypatch,
        FakePaymentService(
            create_result={"order_id_mp": "mp-1", "status": "processed", "mapped_status": "approved"}
        ),
    )

    response = client.post(
        f"/api/v1/payments/create-preference?order_id={order.id}",
        json=_create_payload(installments=3),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "approved"
    assert body["order_id_mp"] == "mp-1"
    assert fake.create_calls[0]["payment_method_id"] == "visa"
    assert fake.create_calls[0]["installments"] == 3
    assert fake.create_calls[0]["order_id"] == str(order.id)

    db_session.expire_all()
    refreshed_order = db_session.get(Order, order.id)
    payment = db_session.get(Payment, uuid.UUID(body["payment_id"]))
    assert refreshed_order.status == OrderStatus.PAID
    assert refreshed_order.paid_at is not None
    assert payment.status == PaymentStatus.APPROVED
    assert payment.provider_payment_id == "mp-1"


@pytest.mark.parametrize(
    ("mapped_status", "expected_payment", "expected_order"),
    [
        ("rejected", PaymentStatus.REJECTED, OrderStatus.PENDING_PAYMENT),
        ("pending", PaymentStatus.PENDING, OrderStatus.PENDING_PAYMENT),
    ],
)
def test_create_preference_rejected_and_pending_states(
    client, db_session, monkeypatch, mapped_status, expected_payment, expected_order
):
    user = _login(client, db_session)
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=user, status=OrderStatus.DRAFT)
    _patch_service(
        monkeypatch,
        FakePaymentService(
            create_result={
                "order_id_mp": f"mp-{mapped_status}",
                "status": mapped_status,
                "mapped_status": mapped_status,
            }
        ),
    )

    response = client.post(
        f"/api/v1/payments/create-preference?order_id={order.id}",
        json=_create_payload(),
    )

    assert response.status_code == 200
    body = response.json()
    db_session.expire_all()
    payment = db_session.get(Payment, uuid.UUID(body["payment_id"]))
    refreshed_order = db_session.get(Order, order.id)
    assert payment.status == expected_payment
    assert refreshed_order.status == expected_order


def test_create_preference_requires_authentication(client, db_session, monkeypatch):
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, guest_id=str(uuid.uuid4()))
    fake = _patch_service(monkeypatch, FakePaymentService(create_result={}))

    response = client.post(
        f"/api/v1/payments/create-preference?order_id={order.id}",
        json=_create_payload(),
    )

    assert response.status_code == 401
    assert fake.create_calls == []


def test_create_preference_rejects_other_users_order(client, db_session, monkeypatch):
    _login(client, db_session, "buyer@example.com")
    owner = _create_user(db_session, "owner@example.com")
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=owner, status=OrderStatus.DRAFT)
    fake = _patch_service(monkeypatch, FakePaymentService(create_result={}))

    response = client.post(
        f"/api/v1/payments/create-preference?order_id={order.id}",
        json=_create_payload(),
    )

    assert response.status_code in (403, 404)
    assert fake.create_calls == []


def test_create_preference_rejects_already_paid_order(client, db_session, monkeypatch):
    user = _login(client, db_session)
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=user, status=OrderStatus.DRAFT)
    _create_payment(db_session, order, status=PaymentStatus.APPROVED)
    fake = _patch_service(monkeypatch, FakePaymentService(create_result={}))

    response = client.post(
        f"/api/v1/payments/create-preference?order_id={order.id}",
        json=_create_payload(),
    )

    assert response.status_code == 409
    assert fake.create_calls == []


@pytest.mark.parametrize(
    "overrides",
    [
        {"payment_method_id": ""},
        {"payment_method_id": None},
        {"installments": 0},
        {"installments": 25},
        {"installments": "abc"},
        {"card_token": ""},
    ],
)
def test_create_preference_validation_errors_return_400(
    client, db_session, monkeypatch, overrides
):
    user = _login(client, db_session)
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=user, status=OrderStatus.DRAFT)
    fake = _patch_service(monkeypatch, FakePaymentService(create_result={}))

    response = client.post(
        f"/api/v1/payments/create-preference?order_id={order.id}",
        json=_create_payload(**overrides),
    )

    assert response.status_code == 400
    assert fake.create_calls == []


def test_create_preference_provider_error_returns_503(client, db_session, monkeypatch):
    user = _login(client, db_session)
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=user, status=OrderStatus.DRAFT)
    _patch_service(
        monkeypatch,
        FakePaymentService(create_error=PaymentServiceError("MP down")),
    )

    response = client.post(
        f"/api/v1/payments/create-preference?order_id={order.id}",
        json=_create_payload(),
    )

    assert response.status_code == 503


# --- T15: upload retention --------------------------------------------------------


def test_cleanup_expired_uploads_deletes_old_and_keeps_recent(tmp_path, monkeypatch):
    upload_dir = tmp_path / "uploads"
    old_dir = upload_dir / "guest-old"
    old_dir.mkdir(parents=True)
    old_file = old_dir / "old.png"
    old_file.write_bytes(b"old-image")
    recent_file = upload_dir / "recent.png"
    recent_file.write_bytes(b"new-image")

    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    old_timestamp = (now.timestamp()) - 100 * 86400
    recent_timestamp = (now.timestamp()) - 10 * 86400
    os.utime(old_file, (old_timestamp, old_timestamp))
    os.utime(recent_file, (recent_timestamp, recent_timestamp))
    monkeypatch.setattr(storage_service, "UPLOAD_DIR", upload_dir)

    summary = storage_service.cleanup_expired_uploads(90, now=now)

    assert not old_file.exists()
    assert recent_file.exists()
    assert summary["deleted_files"] == 1
    assert summary["retention_days"] == 90
    assert summary["freed_bytes"] == len(b"old-image")


def test_cleanup_expired_uploads_uses_configured_retention_days(tmp_path, monkeypatch):
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True)
    old_file = upload_dir / "old.png"
    old_file.write_bytes(b"data")
    now = datetime(2026, 6, 1, tzinfo=timezone.utc)
    old_timestamp = now.timestamp() - 20 * 86400
    os.utime(old_file, (old_timestamp, old_timestamp))
    monkeypatch.setattr(storage_service, "UPLOAD_DIR", upload_dir)
    monkeypatch.setattr(settings, "UPLOAD_RETENTION_DAYS", 10)

    summary = storage_service.cleanup_expired_uploads(now=now)

    assert not old_file.exists()
    assert summary["deleted_files"] == 1
    assert summary["retention_days"] == 10


def test_cleanup_expired_uploads_handles_missing_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "UPLOAD_DIR", tmp_path / "missing")
    summary = storage_service.cleanup_expired_uploads(90)
    assert summary == {
        "deleted_files": 0,
        "deleted_dirs": 0,
        "freed_bytes": 0,
        "retention_days": 90,
    }


def test_order_image_missing_after_cleanup_returns_404(client, db_session, monkeypatch, tmp_path):
    user = _login(client, db_session)
    experience = _create_experience(db_session)
    order = _create_order(db_session, experience, user=user, status=OrderStatus.DRAFT)
    monkeypatch.setattr(storage_service, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(storage_service, "BASE_DIR", tmp_path)

    response = client.get(f"/api/v1/orders/{order.id}/image")

    assert response.status_code == 404
