from abc import ABC, abstractmethod
from typing import Any

import mercadopago

from ..core.config import settings


class PaymentServiceError(Exception):
    """Error al comunicarse con el proveedor de pagos o al procesar su respuesta."""


class PaymentService(ABC):
    @abstractmethod
    def create_preference(self, order_id: str, amount: float, currency: str, description: str) -> dict:
        """Retorna {"preference_id": str, "init_point": str}"""
        raise NotImplementedError

    @abstractmethod
    def process_webhook(self, payload: dict) -> dict:
        """Procesa notificación de Mercado Pago. Retorna {"status": str, "provider_payment_id": str}"""
        raise NotImplementedError


class MercadoPagoService(PaymentService):
    def __init__(self, access_token: str):
        self.sdk = mercadopago.SDK(access_token)

    def create_preference(self, order_id: str, amount: float, currency: str, description: str) -> dict:
        preference_data = {
            "items": [
                {
                    "title": description,
                    "quantity": 1,
                    "unit_price": float(amount),
                    "currency_id": currency,
                }
            ],
            "back_urls": {
                "success": settings.MERCADOPAGO_SUCCESS_URL,
                "failure": settings.MERCADOPAGO_FAILURE_URL,
                "pending": settings.MERCADOPAGO_PENDING_URL,
            },
            "notification_url": settings.MERCADOPAGO_WEBHOOK_URL,
            "external_reference": order_id,
            "auto_return": "approved",
        }

        try:
            response = self.sdk.preference().create(preference_data)
        except Exception as exc:
            raise PaymentServiceError(f"Error creating preference: {exc}") from exc

        if response.get("status") != 201:
            raise PaymentServiceError(f"Error creating preference: {response}")

        preference = response.get("response") or {}
        try:
            return {
                "preference_id": preference["id"],
                "init_point": preference["init_point"],
            }
        except (KeyError, TypeError) as exc:
            raise PaymentServiceError(f"Invalid preference response: {response}") from exc

    def process_webhook(self, payload: dict) -> dict:
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict) or "id" not in data or data["id"] in (None, ""):
            raise PaymentServiceError("Invalid webhook payload")

        payment_id = data["id"]

        try:
            payment_info = self.sdk.payment().get(payment_id)
        except Exception as exc:
            raise PaymentServiceError(f"Error getting payment info: {exc}") from exc

        if payment_info.get("status") != 200:
            raise PaymentServiceError(f"Error getting payment info: {payment_info}")

        payment_data: Any = payment_info.get("response") or {}
        try:
            status = payment_data["status"]
            provider_payment_id = payment_data["id"]
        except (KeyError, TypeError) as exc:
            raise PaymentServiceError(f"Invalid payment response: {payment_info}") from exc

        return {
            "status": status,
            "provider_payment_id": str(provider_payment_id),
            "external_reference": payment_data.get("external_reference"),
        }


def build_payment_service() -> PaymentService:
    if not settings.MERCADOPAGO_ACCESS_TOKEN:
        raise PaymentServiceError("MERCADOPAGO_ACCESS_TOKEN is not configured")
    return MercadoPagoService(settings.MERCADOPAGO_ACCESS_TOKEN)
