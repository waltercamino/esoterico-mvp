import hashlib
import hmac
import uuid
from abc import ABC, abstractmethod

import httpx

from ..core.config import settings


class PaymentServiceError(Exception):
    """Error al comunicarse con el proveedor de pagos o al procesar su respuesta."""


class PaymentService(ABC):
    @abstractmethod
    def create_preference(
        self,
        order_id: str,
        amount: float,
        currency: str,
        description: str,
        card_token: str,
        payer_email: str,
        payment_method_id: str,
        installments: int = 1,
    ) -> dict:
        """Retorna {"order_id_mp": str, "status": str, "mapped_status": str}"""
        raise NotImplementedError

    @abstractmethod
    def process_webhook(self, payload: dict) -> dict:
        """Procesa notificación de Mercado Pago. Retorna {"status": str, "provider_payment_id": str}"""
        raise NotImplementedError


ORDER_STATUS_MAP = {
    "approved": "approved",
    "processed": "approved",
    "cancelled": "rejected",
    "canceled": "rejected",
    "expired": "rejected",
    "rejected": "rejected",
    "failed": "rejected",
    "refunded": "refunded",
    "charged_back": "refunded",
    "pending": "pending",
    "action_required": "pending",
    "waiting_payment": "pending",
    "in_process": "pending",
    "processing": "pending",
    "created": "pending",
}


def map_order_status(raw_status: str | None) -> str:
    return ORDER_STATUS_MAP.get(str(raw_status or "").lower(), "pending")


def parse_webhook_signature(signature_header: str | None) -> tuple[str, str] | None:
    """Extrae (ts, v1) del header x-signature de Mercado Pago."""
    if not signature_header:
        return None
    parts: dict[str, str] = {}
    for chunk in signature_header.split(","):
        if "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        key = key.strip().lower()
        value = value.strip()
        if key and value:
            parts[key] = value
    ts = parts.get("ts")
    v1 = parts.get("v1")
    if not ts or not v1:
        return None
    return ts, v1


def verify_webhook_signature(
    data_id: str | None,
    signature_header: str | None,
    request_id: str | None,
    secret: str | None,
) -> bool:
    """Valida x-signature de Mercado Pago con HMAC-SHA256 y comparación constante."""
    if not secret or not data_id or not request_id:
        return False
    parsed = parse_webhook_signature(signature_header)
    if parsed is None:
        return False
    ts, received_signature = parsed
    manifest = f"id:{data_id};request-id:{request_id};ts:{ts};"
    expected_signature = hmac.new(
        secret.encode("utf-8"),
        manifest.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(received_signature.lower(), expected_signature.lower())


class MercadoPagoService(PaymentService):
    def __init__(self, access_token: str):
        self.access_token = access_token
        self.base_url = "https://api.mercadopago.com/v1/orders"

    @staticmethod
    def _build_order_payload(
        *,
        order_id: str,
        amount: float,
        description: str,
        card_token: str,
        payer_email: str,
        payment_method_id: str,
        installments: int,
    ) -> dict:
        formatted_amount = f"{float(amount):.2f}"
        payload: dict = {
            "type": "online",
            "processing_mode": "automatic",
            "external_reference": order_id,
            "description": description,
            "total_amount": formatted_amount,
            "payer": {"email": payer_email},
            "transactions": {
                "payments": [
                    {
                        "amount": formatted_amount,
                        "payment_method": {
                            "id": payment_method_id,
                            "type": "credit_card",
                            "token": card_token,
                            "installments": installments,
                        },
                    }
                ]
            },
        }

        if settings.MERCADOPAGO_WEBHOOK_URL:
            payload["notification_url"] = settings.MERCADOPAGO_WEBHOOK_URL

        back_urls = {
            key: value
            for key, value in (
                ("success", settings.MERCADOPAGO_SUCCESS_URL),
                ("failure", settings.MERCADOPAGO_FAILURE_URL),
                ("pending", settings.MERCADOPAGO_PENDING_URL),
            )
            if value
        }
        if back_urls:
            payload["back_urls"] = back_urls

        return payload

    def create_preference(
        self,
        order_id: str,
        amount: float,
        currency: str,
        description: str,
        card_token: str,
        payer_email: str,
        payment_method_id: str,
        installments: int = 1,
    ) -> dict:
        idempotency_key = str(
            uuid.uuid5(uuid.NAMESPACE_URL, f"order:{order_id}:card_token:{card_token}")
        )
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "X-Idempotency-Key": idempotency_key,
        }

        payload = self._build_order_payload(
            order_id=order_id,
            amount=amount,
            description=description,
            card_token=card_token,
            payer_email=payer_email,
            payment_method_id=payment_method_id,
            installments=installments,
        )

        try:
            response = httpx.post(self.base_url, json=payload, headers=headers, timeout=20.0)
            response.raise_for_status()
            data = response.json()
            return {
                "order_id_mp": data["id"],
                "status": data.get("status"),
                "mapped_status": map_order_status(data.get("status")),
            }
        except Exception as e:
            raise PaymentServiceError(f"Error creando Order en MP: {e}") from e

    def process_webhook(self, payload: dict) -> dict:
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict) or not data.get("id"):
            raise PaymentServiceError("Invalid webhook payload")

        order_id_mp = str(data["id"])
        headers = {"Authorization": f"Bearer {self.access_token}"}

        try:
            response = httpx.get(
                f"{self.base_url}/{order_id_mp}", headers=headers, timeout=10.0
            )
            response.raise_for_status()
            order_data = response.json()
        except Exception as exc:
            raise PaymentServiceError(f"Error consultando Order en MP: {exc}") from exc

        raw_status = str(order_data.get("status") or "").lower()
        mapped_status = map_order_status(raw_status)

        return {
            "status": mapped_status,
            "provider_payment_id": str(order_data.get("id") or order_id_mp),
            "external_reference": order_data.get("external_reference"),
        }


def build_payment_service() -> PaymentService:
    if not settings.MERCADOPAGO_ACCESS_TOKEN:
        raise PaymentServiceError("MERCADOPAGO_ACCESS_TOKEN is not configured")
    return MercadoPagoService(settings.MERCADOPAGO_ACCESS_TOKEN)
