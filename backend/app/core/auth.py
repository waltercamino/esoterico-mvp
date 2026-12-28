import base64
import hashlib
import hmac
import json
import time

from .config import settings


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def _sign_payload(payload: dict) -> str:
    raw = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        raw.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    return f"{raw}.{signature}"


def _verify_token(token: str | None) -> dict | None:
    if not token or "." not in token:
        return None
    raw, signature = token.rsplit(".", 1)
    expected = hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        raw.encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return None
    try:
        payload = json.loads(_b64url_decode(raw))
    except (ValueError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    exp = payload.get("exp")
    if not isinstance(exp, (int, float)) or exp < time.time():
        return None
    return payload


def create_session_token(user_id: str) -> str:
    return _sign_payload(
        {
            "sub": str(user_id),
            "typ": "session",
            "exp": int(time.time()) + settings.SESSION_EXPIRE_DAYS * 86400,
        }
    )


def decode_session_token(token: str | None) -> str | None:
    payload = _verify_token(token)
    if not payload or payload.get("typ") != "session":
        return None
    subject = payload.get("sub")
    return str(subject) if subject else None


def is_safe_redirect(target: str | None) -> bool:
    return (
        isinstance(target, str)
        and target.startswith("/")
        and not target.startswith("//")
        and "\\" not in target
    )


def sanitize_redirect(target: str | None) -> str:
    return target if is_safe_redirect(target) else "/"


def create_oauth_state(redirect_to: str | None) -> str:
    return _sign_payload(
        {
            "typ": "oauth",
            "redirect_to": sanitize_redirect(redirect_to),
            "exp": int(time.time()) + settings.OAUTH_STATE_EXPIRE_SECONDS,
        }
    )


def decode_oauth_state(state: str | None) -> str:
    payload = _verify_token(state)
    if not payload or payload.get("typ") != "oauth":
        return "/"
    return sanitize_redirect(payload.get("redirect_to"))


def is_production() -> bool:
    return settings.ENVIRONMENT.lower() in {"production", "prod"}


def build_apple_client_secret() -> str | None:
    if not (
        settings.APPLE_CLIENT_ID
        and settings.APPLE_TEAM_ID
        and settings.APPLE_KEY_ID
        and settings.APPLE_PRIVATE_KEY
    ):
        return None

    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

    now = int(time.time())
    header = {"alg": "ES256", "kid": settings.APPLE_KEY_ID, "typ": "JWT"}
    payload = {
        "iss": settings.APPLE_TEAM_ID,
        "iat": now,
        "exp": now + 3600,
        "aud": "https://appleid.apple.com",
        "sub": settings.APPLE_CLIENT_ID,
    }
    signing_input = (
        f"{_b64url_encode(json.dumps(header, separators=(',', ':')).encode('utf-8'))}."
        f"{_b64url_encode(json.dumps(payload, separators=(',', ':')).encode('utf-8'))}"
    )
    private_key = serialization.load_pem_private_key(
        settings.APPLE_PRIVATE_KEY.replace("\\n", "\n").encode("utf-8"),
        password=None,
    )
    if not isinstance(private_key, ec.EllipticCurvePrivateKey):
        raise ValueError("APPLE_PRIVATE_KEY must be an EC private key")

    der_signature = private_key.sign(
        signing_input.encode("ascii"),
        ec.ECDSA(hashes.SHA256()),
    )
    r, s = decode_dss_signature(der_signature)
    raw_signature = r.to_bytes(32, "big") + s.to_bytes(32, "big")
    return f"{signing_input}.{_b64url_encode(raw_signature)}"
