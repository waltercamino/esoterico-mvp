import base64
import hashlib
import hmac
import json
import time
from pathlib import Path

import httpx
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import (
    decode_dss_signature,
    encode_dss_signature,
)

from .config import settings

GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
APPLE_JWKS_URL = "https://appleid.apple.com/auth/keys"
GOOGLE_ISSUERS = frozenset({"accounts.google.com", "https://accounts.google.com"})
APPLE_ISSUER = "https://appleid.apple.com"
CLOCK_SKEW_SECONDS = 30
JWKS_CACHE_TTL_SECONDS = 300
_jwks_cache: dict[str, tuple[float, dict]] = {}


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


def create_oauth_state(
    redirect_to: str | None,
    *,
    guest_id: str | None = None,
    nonce: str | None = None,
) -> str:
    payload: dict = {
        "typ": "oauth",
        "redirect_to": sanitize_redirect(redirect_to),
        "exp": int(time.time()) + settings.OAUTH_STATE_EXPIRE_SECONDS,
    }
    if guest_id:
        payload["guest_id"] = str(guest_id)
    if nonce:
        payload["nonce"] = nonce
    return _sign_payload(payload)


def decode_oauth_state_payload(state: str | None) -> dict:
    payload = _verify_token(state)
    if not payload or payload.get("typ") != "oauth":
        return {}
    return payload


def decode_oauth_state(state: str | None) -> str:
    payload = decode_oauth_state_payload(state)
    if not payload:
        return "/"
    return sanitize_redirect(payload.get("redirect_to"))


def is_production() -> bool:
    return settings.ENVIRONMENT.lower() in {"production", "prod"}


def _apple_private_key_pem() -> str | None:
    if settings.APPLE_PRIVATE_KEY:
        return settings.APPLE_PRIVATE_KEY.replace("\\n", "\n")
    if settings.APPLE_PRIVATE_KEY_PATH:
        try:
            return Path(settings.APPLE_PRIVATE_KEY_PATH).read_text(encoding="utf-8").strip()
        except OSError:
            return None
    return None


def is_apple_configured() -> bool:
    return bool(
        settings.APPLE_CLIENT_ID
        and settings.APPLE_TEAM_ID
        and settings.APPLE_KEY_ID
        and (settings.APPLE_PRIVATE_KEY or settings.APPLE_PRIVATE_KEY_PATH)
    )


def build_apple_client_secret() -> str | None:
    private_key_pem = _apple_private_key_pem()
    if not (
        settings.APPLE_CLIENT_ID
        and settings.APPLE_TEAM_ID
        and settings.APPLE_KEY_ID
        and private_key_pem
    ):
        return None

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
        private_key_pem.encode("utf-8"),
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


def _decode_jwt_json(segment: str) -> dict:
    decoded = json.loads(_b64url_decode(segment))
    if not isinstance(decoded, dict):
        raise ValueError("Invalid JWT segment")
    return decoded


def _split_jwt(token: str) -> tuple[dict, dict, bytes, bytes]:
    if not isinstance(token, str) or token.count(".") != 2:
        raise ValueError("Invalid JWT format")
    header_segment, payload_segment, signature_segment = token.split(".")
    try:
        header = _decode_jwt_json(header_segment)
        payload = _decode_jwt_json(payload_segment)
        signature = _b64url_decode(signature_segment)
    except (ValueError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid JWT encoding") from exc
    signing_input = f"{header_segment}.{payload_segment}".encode("ascii")
    return header, payload, signing_input, signature


def _b64url_to_int(segment: str) -> int:
    return int.from_bytes(_b64url_decode(segment), "big")


async def _fetch_jwks(url: str) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()
    if not isinstance(data, dict) or not isinstance(data.get("keys"), list):
        raise ValueError("Invalid JWKS response")
    return data


async def _get_jwks(url: str, *, force_refresh: bool = False) -> dict:
    cached = _jwks_cache.get(url)
    now = time.time()
    if not force_refresh and cached and cached[0] > now:
        return cached[1]
    jwks = await _fetch_jwks(url)
    _jwks_cache[url] = (now + JWKS_CACHE_TTL_SECONDS, jwks)
    return jwks


def clear_jwks_cache() -> None:
    _jwks_cache.clear()


async def _get_jwk(url: str, kid: str | None) -> dict:
    for force_refresh in (False, True):
        try:
            jwks = await _get_jwks(url, force_refresh=force_refresh)
        except (httpx.HTTPError, ValueError) as exc:
            raise ValueError(f"Could not fetch JWKS: {exc}") from exc
        matches = [key for key in jwks["keys"] if isinstance(key, dict) and key.get("kid") == kid]
        if matches:
            return matches[0]
        if not force_refresh and kid is None and len(jwks["keys"]) == 1:
            return jwks["keys"][0]
    raise ValueError("No matching JWKS key found")


def _verify_rs256_jwk(jwk: dict, signing_input: bytes, signature: bytes) -> None:
    if jwk.get("kty") != "RSA":
        raise ValueError("Unexpected JWK type for RS256")
    try:
        public_key = rsa.RSAPublicNumbers(
            _b64url_to_int(jwk["e"]),
            _b64url_to_int(jwk["n"]),
        ).public_key()
        public_key.verify(signature, signing_input, padding.PKCS1v15(), hashes.SHA256())
    except (KeyError, ValueError, InvalidSignature) as exc:
        raise ValueError("Invalid JWT signature") from exc


def _verify_es256_jwk(jwk: dict, signing_input: bytes, signature: bytes) -> None:
    if jwk.get("kty") != "EC" or jwk.get("crv") != "P-256":
        raise ValueError("Unexpected JWK type for ES256")
    if len(signature) != 64:
        raise ValueError("Invalid ES256 signature length")
    r = int.from_bytes(signature[:32], "big")
    s = int.from_bytes(signature[32:], "big")
    try:
        public_key = ec.EllipticCurvePublicNumbers(
            _b64url_to_int(jwk["x"]),
            _b64url_to_int(jwk["y"]),
            ec.SECP256R1(),
        ).public_key()
        public_key.verify(
            encode_dss_signature(r, s),
            signing_input,
            ec.ECDSA(hashes.SHA256()),
        )
    except (KeyError, ValueError, InvalidSignature) as exc:
        raise ValueError("Invalid JWT signature") from exc


def _validate_standard_claims(
    claims: dict,
    *,
    allowed_issuers: frozenset[str],
    audience: str | None,
    expected_nonce: str | None,
) -> None:
    now = time.time()
    issuer = claims.get("iss")
    if issuer not in allowed_issuers:
        raise ValueError("Invalid token issuer")

    if not audience:
        raise ValueError("OAuth audience is not configured")
    token_audience = claims.get("aud")
    if isinstance(token_audience, list):
        audience_matches = audience in token_audience
    else:
        audience_matches = token_audience == audience
    if not audience_matches:
        raise ValueError("Invalid token audience")

    exp = claims.get("exp")
    if not isinstance(exp, (int, float)) or exp <= now - CLOCK_SKEW_SECONDS:
        raise ValueError("Token has expired")
    nbf = claims.get("nbf")
    if isinstance(nbf, (int, float)) and nbf > now + CLOCK_SKEW_SECONDS:
        raise ValueError("Token is not valid yet")

    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("Token subject is missing")

    if expected_nonce is not None and claims.get("nonce") != expected_nonce:
        raise ValueError("Invalid token nonce")


async def verify_google_id_token(token: str, *, expected_nonce: str | None = None) -> dict:
    header, claims, signing_input, signature = _split_jwt(token)
    if header.get("alg") != "RS256":
        raise ValueError("Unexpected Google id_token algorithm")
    jwk = await _get_jwk(GOOGLE_JWKS_URL, header.get("kid"))
    _verify_rs256_jwk(jwk, signing_input, signature)
    _validate_standard_claims(
        claims,
        allowed_issuers=GOOGLE_ISSUERS,
        audience=settings.GOOGLE_CLIENT_ID,
        expected_nonce=expected_nonce,
    )
    email = claims.get("email")
    if not isinstance(email, str) or not email.strip():
        raise ValueError("Google token does not include an email")
    email_verified = claims.get("email_verified")
    if not (email_verified is True or str(email_verified).lower() == "true"):
        raise ValueError("Google account email is not verified")
    return claims


async def verify_apple_id_token(token: str, *, expected_nonce: str | None = None) -> dict:
    header, claims, signing_input, signature = _split_jwt(token)
    if header.get("alg") != "ES256":
        raise ValueError("Unexpected Apple id_token algorithm")
    jwk = await _get_jwk(APPLE_JWKS_URL, header.get("kid"))
    _verify_es256_jwk(jwk, signing_input, signature)
    _validate_standard_claims(
        claims,
        allowed_issuers=frozenset({APPLE_ISSUER}),
        audience=settings.APPLE_CLIENT_ID,
        expected_nonce=expected_nonce,
    )
    return claims
