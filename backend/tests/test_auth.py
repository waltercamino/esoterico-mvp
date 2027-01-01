import asyncio
import json
import time
import uuid
from urllib.parse import parse_qs, urlparse

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from sqlalchemy import select

from app.api import auth as auth_api
from app.core import auth as auth_core
from app.core.config import settings
from app.models.experience import Experience
from app.models.order import Order, OrderStatus
from app.models.user import User

GOOGLE_CLIENT_ID = "google-test-client"
APPLE_CLIENT_ID = "apple-test-client"


def _b64url(data: bytes) -> str:
    import base64

    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_int(value: int) -> str:
    length = (value.bit_length() + 7) // 8 or 1
    return _b64url(value.to_bytes(length, "big"))


def _make_rsa_key(kid: str = "google-test") -> tuple[rsa.RSAPrivateKey, dict]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    numbers = private_key.public_key().public_numbers()
    jwk = {
        "kty": "RSA",
        "kid": kid,
        "alg": "RS256",
        "use": "sig",
        "n": _b64url_int(numbers.n),
        "e": _b64url_int(numbers.e),
    }
    return private_key, jwk


def _make_ec_key(kid: str = "apple-test") -> tuple[ec.EllipticCurvePrivateKey, dict]:
    private_key = ec.generate_private_key(ec.SECP256R1())
    numbers = private_key.public_key().public_numbers()
    jwk = {
        "kty": "EC",
        "kid": kid,
        "crv": "P-256",
        "alg": "ES256",
        "use": "sig",
        "x": _b64url_int(numbers.x),
        "y": _b64url_int(numbers.y),
    }
    return private_key, jwk


def _sign_jwt(private_key, claims: dict, *, alg: str, kid: str) -> str:
    header = {"alg": alg, "kid": kid, "typ": "JWT"}
    signing_input = (
        f"{_b64url(json.dumps(header, separators=(',', ':')).encode('utf-8'))}."
        f"{_b64url(json.dumps(claims, separators=(',', ':')).encode('utf-8'))}"
    )
    if isinstance(private_key, rsa.RSAPrivateKey):
        signature = private_key.sign(
            signing_input.encode("ascii"),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
    else:
        der_signature = private_key.sign(
            signing_input.encode("ascii"),
            ec.ECDSA(hashes.SHA256()),
        )
        r, s = decode_dss_signature(der_signature)
        signature = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return f"{signing_input}.{_b64url(signature)}"


def _google_claims(**overrides) -> dict:
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com",
        "aud": GOOGLE_CLIENT_ID,
        "sub": "google-sub-1",
        "email": "new.user@example.com",
        "email_verified": True,
        "name": "Nuevo Usuario",
        "picture": "https://example.com/avatar.png",
        "iat": now,
        "exp": now + 300,
    }
    claims.update(overrides)
    return claims


def _apple_claims(**overrides) -> dict:
    now = int(time.time())
    claims = {
        "iss": auth_core.APPLE_ISSUER,
        "aud": APPLE_CLIENT_ID,
        "sub": "apple-sub-1",
        "email": "apple.user@example.com",
        "iat": now,
        "exp": now + 300,
    }
    claims.update(overrides)
    return claims


@pytest.fixture
def google_keys(monkeypatch):
    key, jwk = _make_rsa_key()
    other_key, _ = _make_rsa_key()

    async def fake_fetch(url: str) -> dict:
        assert url == auth_core.GOOGLE_JWKS_URL
        return {"keys": [jwk]}

    monkeypatch.setattr(auth_core, "_fetch_jwks", fake_fetch)
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", GOOGLE_CLIENT_ID)
    auth_core.clear_jwks_cache()
    yield key, other_key
    auth_core.clear_jwks_cache()


@pytest.fixture
def apple_keys(monkeypatch):
    key, jwk = _make_ec_key()
    other_key, _ = _make_ec_key()

    async def fake_fetch(url: str) -> dict:
        assert url == auth_core.APPLE_JWKS_URL
        return {"keys": [jwk]}

    monkeypatch.setattr(auth_core, "_fetch_jwks", fake_fetch)
    monkeypatch.setattr(settings, "APPLE_CLIENT_ID", APPLE_CLIENT_ID)
    auth_core.clear_jwks_cache()
    yield key, other_key
    auth_core.clear_jwks_cache()


def _create_guest_order(db) -> tuple[Order, str]:
    experience = Experience(
        slug="lectura-de-manos",
        name="Lectura de Manos",
        description="Lectura simbólica de la palma",
        price=1200,
        currency="ARS",
        input_type="image",
        active=True,
    )
    db.add(experience)
    db.flush()
    guest_id = str(uuid.uuid4())
    order = Order(
        experience_id=experience.id,
        guest_id=guest_id,
        status=OrderStatus.DRAFT,
        input_data={},
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order, guest_id


def _state_from_login_response(response) -> str:
    location = response.headers["location"]
    return parse_qs(urlparse(location).query)["state"][0]


class _FakeResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


def _patch_token_endpoint(monkeypatch, id_token: str | None) -> None:
    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc) -> bool:
            return False

        async def post(self, url, data=None, headers=None):
            return _FakeResponse({"id_token": id_token} if id_token else {})

    monkeypatch.setattr(auth_api.httpx, "AsyncClient", FakeAsyncClient)


# --- Google id_token verification -------------------------------------------------


def test_verify_google_id_token_accepts_valid_token(google_keys):
    key, _ = google_keys
    token = _sign_jwt(key, _google_claims(nonce="n-1"), alg="RS256", kid="google-test")

    claims = asyncio.run(auth_core.verify_google_id_token(token, expected_nonce="n-1"))

    assert claims["email"] == "new.user@example.com"
    assert claims["sub"] == "google-sub-1"


@pytest.mark.parametrize(
    "case",
    [
        "bad_signature",
        "bad_audience",
        "expired",
        "email_not_verified",
        "bad_nonce",
        "bad_issuer",
    ],
)
def test_verify_google_id_token_rejects_invalid_tokens(google_keys, case):
    key, other_key = google_keys
    claims = _google_claims(nonce="n-1")
    signing_key = key
    expected_nonce = "n-1"

    if case == "bad_signature":
        signing_key = other_key
    elif case == "bad_audience":
        claims["aud"] = "other-client"
    elif case == "expired":
        claims["exp"] = int(time.time()) - 3600
    elif case == "email_not_verified":
        claims["email_verified"] = False
    elif case == "bad_nonce":
        expected_nonce = "different-nonce"
    elif case == "bad_issuer":
        claims["iss"] = "https://evil.example.com"

    token = _sign_jwt(signing_key, claims, alg="RS256", kid="google-test")
    with pytest.raises(ValueError):
        asyncio.run(auth_core.verify_google_id_token(token, expected_nonce=expected_nonce))


def test_verify_google_id_token_rejects_non_rs256_alg(google_keys):
    key, _ = google_keys
    token = _sign_jwt(key, _google_claims(), alg="HS256", kid="google-test")
    with pytest.raises(ValueError):
        asyncio.run(auth_core.verify_google_id_token(token))


# --- Apple id_token verification --------------------------------------------------


def test_verify_apple_id_token_accepts_valid_token(apple_keys):
    key, _ = apple_keys
    token = _sign_jwt(key, _apple_claims(nonce="apple-nonce"), alg="ES256", kid="apple-test")

    claims = asyncio.run(auth_core.verify_apple_id_token(token, expected_nonce="apple-nonce"))

    assert claims["email"] == "apple.user@example.com"
    assert claims["sub"] == "apple-sub-1"


@pytest.mark.parametrize(
    "case",
    ["bad_signature", "bad_audience", "expired", "bad_nonce", "bad_issuer"],
)
def test_verify_apple_id_token_rejects_invalid_tokens(apple_keys, case):
    key, other_key = apple_keys
    claims = _apple_claims(nonce="apple-nonce")
    signing_key = key
    expected_nonce = "apple-nonce"

    if case == "bad_signature":
        signing_key = other_key
    elif case == "bad_audience":
        claims["aud"] = "other-client"
    elif case == "expired":
        claims["exp"] = int(time.time()) - 3600
    elif case == "bad_nonce":
        expected_nonce = "different-nonce"
    elif case == "bad_issuer":
        claims["iss"] = "https://evil.example.com"

    token = _sign_jwt(signing_key, claims, alg="ES256", kid="apple-test")
    with pytest.raises(ValueError):
        asyncio.run(auth_core.verify_apple_id_token(token, expected_nonce=expected_nonce))


def test_verify_apple_id_token_rejects_non_es256_alg(apple_keys):
    key, _ = apple_keys
    token = _sign_jwt(key, _apple_claims(), alg="RS256", kid="apple-test")
    with pytest.raises(ValueError):
        asyncio.run(auth_core.verify_apple_id_token(token))


# --- Token exchange helpers -------------------------------------------------------


def test_exchange_google_code_returns_verified_profile(google_keys, monkeypatch):
    key, _ = google_keys
    token = _sign_jwt(key, _google_claims(nonce="n-1"), alg="RS256", kid="google-test")
    _patch_token_endpoint(monkeypatch, token)

    profile = asyncio.run(auth_api._exchange_google_code("code", "n-1"))

    assert profile["email"] == "new.user@example.com"
    assert profile["name"] == "Nuevo Usuario"


def test_exchange_google_code_rejects_invalid_id_token(google_keys, monkeypatch):
    key, other_key = google_keys
    token = _sign_jwt(other_key, _google_claims(nonce="n-1"), alg="RS256", kid="google-test")
    _patch_token_endpoint(monkeypatch, token)

    with pytest.raises(ValueError):
        asyncio.run(auth_api._exchange_google_code("code", "n-1"))


def test_exchange_apple_code_returns_verified_profile(apple_keys, monkeypatch):
    key, _ = apple_keys
    token = _sign_jwt(key, _apple_claims(nonce="apple-nonce"), alg="ES256", kid="apple-test")
    _patch_token_endpoint(monkeypatch, token)
    monkeypatch.setattr(auth_api, "build_apple_client_secret", lambda: "client-secret")

    profile = asyncio.run(auth_api._exchange_apple_code("code", "apple-nonce"))

    assert profile["email"] == "apple.user@example.com"


def test_exchange_apple_code_rejects_invalid_id_token(apple_keys, monkeypatch):
    key, other_key = apple_keys
    token = _sign_jwt(other_key, _apple_claims(nonce="apple-nonce"), alg="ES256", kid="apple-test")
    _patch_token_endpoint(monkeypatch, token)
    monkeypatch.setattr(auth_api, "build_apple_client_secret", lambda: "client-secret")

    with pytest.raises(ValueError):
        asyncio.run(auth_api._exchange_apple_code("code", "apple-nonce"))


# --- Endpoint flows ---------------------------------------------------------------


def test_google_mock_login_creates_session(client, db_session):
    login = client.get(
        "/api/v1/auth/google/login?redirect_to=/experiencia/lectura-de-manos",
        follow_redirects=False,
    )
    assert login.status_code == 302
    state = _state_from_login_response(login)

    callback = client.get(
        "/api/v1/auth/google/callback",
        params={"code": "dev-mock", "state": state},
        follow_redirects=False,
    )

    assert callback.status_code == 302
    assert callback.headers["location"].startswith(f"{settings.FRONTEND_URL.rstrip('/')}/experiencia/lectura-de-manos")

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    body = me.json()
    assert body["email"] == "prueba.google@esoterico.dev"
    assert body["auth_provider"] == "google"


def test_apple_mock_login_creates_session(client, db_session):
    login = client.get("/api/v1/auth/apple/login", follow_redirects=False)
    assert login.status_code == 302
    state = _state_from_login_response(login)

    callback = client.post(
        "/api/v1/auth/apple/callback",
        data={"code": "dev-mock", "state": state},
        follow_redirects=False,
    )

    assert callback.status_code == 302
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    body = me.json()
    assert body["email"] == "prueba.apple@esoterico.dev"
    assert body["auth_provider"] == "apple"


def test_production_without_credentials_disables_mock(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    google_login = client.get("/api/v1/auth/google/login", follow_redirects=False)
    apple_login = client.get("/api/v1/auth/apple/login", follow_redirects=False)
    assert google_login.status_code == 503
    assert apple_login.status_code == 503

    state = auth_core.create_oauth_state("/", nonce="n-1")
    google_callback = client.get(
        "/api/v1/auth/google/callback",
        params={"code": "dev-mock", "state": state},
        follow_redirects=False,
    )
    apple_callback = client.post(
        "/api/v1/auth/apple/callback",
        data={"code": "dev-mock", "state": state},
        follow_redirects=False,
    )
    assert "auth_error=google_invalid_code" in google_callback.headers["location"]
    assert "auth_error=apple_invalid_code" in apple_callback.headers["location"]
    assert db_session.scalars(select(User)).all() == []


def test_callback_rejects_invalid_state(client, db_session):
    google_callback = client.get(
        "/api/v1/auth/google/callback",
        params={"code": "dev-mock", "state": "not-a-valid-state"},
        follow_redirects=False,
    )
    apple_callback = client.post(
        "/api/v1/auth/apple/callback",
        data={"code": "dev-mock", "state": "not-a-valid-state"},
        follow_redirects=False,
    )

    assert "auth_error=google_invalid_state" in google_callback.headers["location"]
    assert "auth_error=apple_invalid_state" in apple_callback.headers["location"]
    assert db_session.scalars(select(User)).all() == []


def test_google_callback_real_flow_creates_user_with_verified_token(
    client, db_session, google_keys, monkeypatch
):
    key, _ = google_keys
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "google-secret")
    nonce = "flow-nonce"
    state = auth_core.create_oauth_state("/resultado/abc", nonce=nonce)
    token = _sign_jwt(
        key,
        _google_claims(nonce=nonce, email="New.User@Example.com"),
        alg="RS256",
        kid="google-test",
    )
    _patch_token_endpoint(monkeypatch, token)

    callback = client.get(
        "/api/v1/auth/google/callback",
        params={"code": "real-code", "state": state},
        follow_redirects=False,
    )

    assert callback.status_code == 302
    assert callback.headers["location"] == f"{settings.FRONTEND_URL.rstrip('/')}/resultado/abc"
    user = db_session.scalars(select(User).where(User.email == "new.user@example.com")).first()
    assert user is not None
    assert user.auth_provider == "google"
    me = client.get("/api/v1/auth/me")
    assert me.json()["email"] == "new.user@example.com"


def test_google_callback_invalid_token_does_not_create_user(
    client, db_session, google_keys, monkeypatch
):
    key, other_key = google_keys
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "google-secret")
    nonce = "flow-nonce"
    state = auth_core.create_oauth_state("/resultado/abc", nonce=nonce)
    token = _sign_jwt(
        other_key,
        _google_claims(nonce=nonce),
        alg="RS256",
        kid="google-test",
    )
    _patch_token_endpoint(monkeypatch, token)

    callback = client.get(
        "/api/v1/auth/google/callback",
        params={"code": "real-code", "state": state},
        follow_redirects=False,
    )

    assert "auth_error=google_failed" in callback.headers["location"]
    assert db_session.scalars(select(User)).all() == []


# --- Upsert and guest migration ---------------------------------------------------


def test_upsert_normalizes_email_and_preserves_name(db_session):
    first = auth_api._upsert_user_and_migrate(
        db_session,
        provider="google",
        email="Mixed.Case@Example.com",
        name="Nombre Original",
    )
    assert first.email == "mixed.case@example.com"

    second = auth_api._upsert_user_and_migrate(
        db_session,
        provider="apple",
        email="MIXED.CASE@example.com",
        name=None,
    )

    assert second.id == first.id
    assert second.name == "Nombre Original"
    assert second.auth_provider == "google"
    assert db_session.scalars(select(User)).all() == [first]


def test_upsert_updates_name_and_migrates_guest_orders(db_session):
    order, guest_id = _create_guest_order(db_session)

    user = auth_api._upsert_user_and_migrate(
        db_session,
        provider="google",
        email="guest@example.com",
        name="Invitado",
        guest_id=guest_id,
    )

    db_session.refresh(order)
    assert order.user_id == user.id
    assert order.guest_id is None


def test_apple_post_callback_migrates_guest_orders_from_state_without_cookie(client, db_session):
    order, guest_id = _create_guest_order(db_session)
    client.cookies.set("guest_id", guest_id)

    login = client.get("/api/v1/auth/apple/login", follow_redirects=False)
    state = _state_from_login_response(login)
    client.cookies.delete("guest_id")

    callback = client.post(
        "/api/v1/auth/apple/callback",
        data={"code": "dev-mock", "state": state},
        follow_redirects=False,
    )

    assert callback.status_code == 302
    db_session.expire_all()
    migrated = db_session.get(Order, order.id)
    assert migrated.user_id is not None
    assert migrated.guest_id is None
    assert "guest_id" not in client.cookies


def test_guest_id_invalid_is_ignored(db_session):
    user = auth_api._upsert_user_and_migrate(
        db_session,
        provider="google",
        email="no-guest@example.com",
        name="Sin Invitado",
        guest_id="not-a-uuid",
    )
    assert db_session.scalars(select(User)).all() == [user]
