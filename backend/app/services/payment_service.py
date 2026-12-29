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
    "rejected": "rejected",
    "failed": "rejected",
    "pending": "pending",
    "action_required": "pending",
    "waiting_payment": "pending",
    "in_process": "pending",
    "processing": "pending",
    "created": "pending",
}


def map_order_status(raw_status: str | None) -> str:
    return ORDER_STATUS_MAP.get(str(raw_status or "").lower(), "pending")


class MercadoPagoService(PaymentService):
    def __init__(self, access_token: str):
        self.access_token = access_token
        self.base_url = "https://api.mercadopago.com/v1/orders"

    def create_preference(
        self,
        order_id: str,
        amount: float,
        currency: str,
        description: str,
        card_token: str,
        payer_email: str,
    ) -> dict:
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "X-Idempotency-Key": str(uuid.uuid4()),
        }

        payload = {
            "type": "online",
            "processing_mode": "automatic",
            "external_reference": order_id,
            "total_amount": f"{float(amount):.2f}",
            "payer": {"email": payer_email},
            "transactions": {
                "payments": [
                    {
                        "amount": f"{float(amount):.2f}",
                        "payment_method": {
                            "id": "master",
                            "type": "credit_card",
                            "token": card_token,
                            "installments": 1,
                        },
                    }
                ]
            },
        }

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
