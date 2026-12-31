from dataclasses import dataclass
from decimal import Decimal
import hashlib
import hmac
import os
from typing import Protocol

import httpx


@dataclass
class InitPaymentResult:
    reference: str
    authorization_url: str
    provider: str


class PaymentGateway(Protocol):
    async def initialize_topup(
        self,
        *,
        email: str,
        amount_ghs: Decimal,
        reference: str,
        channels: list[str] | None = None,
    ) -> InitPaymentResult: ...


class MockPaymentGateway:
    async def initialize_topup(
        self,
        *,
        email: str,
        amount_ghs: Decimal,
        reference: str,
        channels: list[str] | None = None,
    ) -> InitPaymentResult:
        return InitPaymentResult(
            reference=reference,
            authorization_url=f"https://checkout.local.test/pay/{reference}?amount={amount_ghs}",
            provider="mock",
        )


class PaystackGateway:
    def __init__(self, secret_key: str | None = None, base_url: str = "https://api.paystack.co"):
        self.secret_key = secret_key or os.getenv("PAYSTACK_SECRET_KEY", "")
        self.base_url = base_url.rstrip("/")

    async def initialize_topup(
        self,
        *,
        email: str,
        amount_ghs: Decimal,
        reference: str,
        channels: list[str] | None = None,
    ) -> InitPaymentResult:
        if not self.secret_key:
            raise RuntimeError("PAYSTACK_SECRET_KEY is not configured.")
        amount_pesewas = int((amount_ghs * Decimal("100")).quantize(Decimal("1")))
        payload: dict = {
            "email": email,
            "amount": amount_pesewas,
            "currency": "GHS",
            "reference": reference,
        }
        if channels:
            payload["channels"] = channels

        headers = {
            "Authorization": f"Bearer {self.secret_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(f"{self.base_url}/transaction/initialize", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()

        if not data.get("status"):
            raise RuntimeError(f"Paystack init failed: {data.get('message')}")
        auth_url = data["data"]["authorization_url"]
        return InitPaymentResult(reference=reference, authorization_url=auth_url, provider="paystack")


def verify_paystack_signature(raw_body: bytes, signature: str | None, secret_key: str | None = None) -> bool:
    key = secret_key or os.getenv("PAYSTACK_WEBHOOK_SECRET") or os.getenv("PAYSTACK_SECRET_KEY", "")
    if not key or not signature:
        return False
    computed = hmac.new(key.encode("utf-8"), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(computed, signature.strip())


def get_gateway() -> PaymentGateway:
    mode = os.getenv("PAYMENT_GATEWAY_MODE", "mock").lower()
    if mode == "paystack":
        return PaystackGateway()
    return MockPaymentGateway()
