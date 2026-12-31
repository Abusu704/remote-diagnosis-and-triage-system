from decimal import Decimal
import hashlib
import hmac
import json

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.base import Base
from main import app
from payments.router import get_db


def _make_client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionTesting = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = SessionTesting()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_topup_webhook_and_gp_settlement(monkeypatch):
    monkeypatch.setenv("PAYSTACK_WEBHOOK_SECRET", "test_secret")
    client = _make_client()

    init_resp = client.post(
        "/payments/topup/initialize",
        json={
            "user_id": "patient-1",
            "email": "patient1@example.com",
            "amount_ghs": "120.00",
            "idempotency_key": "idem-topup-1",
            "channel": "mobile_money",
        },
    )
    assert init_resp.status_code == 200
    ref = init_resp.json()["reference"]

    webhook_payload = {
        "event": "charge.success",
        "data": {"reference": ref, "amount": 12000},
    }
    raw = json.dumps(webhook_payload).encode("utf-8")
    sig = hmac.new(b"test_secret", raw, hashlib.sha512).hexdigest()

    wh_resp = client.post(
        "/payments/webhooks/paystack",
        content=raw,
        headers={"X-Paystack-Signature": sig, "Content-Type": "application/json"},
    )
    assert wh_resp.status_code == 200

    settle_resp = client.post(
        "/payments/consultations/settle",
        json={
            "patient_user_id": "patient-1",
            "gp_user_id": "gp-1",
            "consultation_ref": "CONS-101",
            "idempotency_key": "idem-cons-101",
            "fee_ghs": "50.00",
            "gp_payout_ghs": "50.00",
        },
    )
    assert settle_resp.status_code == 200
    data = settle_resp.json()
    assert Decimal(str(data["patient_balance"])) == Decimal("70.00")
    assert Decimal(str(data["recipient_balance"])) == Decimal("50.00")


def test_prescription_commission_split(monkeypatch):
    monkeypatch.setenv("PAYSTACK_WEBHOOK_SECRET", "test_secret")
    client = _make_client()

    init_resp = client.post(
        "/payments/topup/initialize",
        json={
            "user_id": "patient-2",
            "email": "patient2@example.com",
            "amount_ghs": "200.00",
            "idempotency_key": "idem-topup-2",
        },
    )
    ref = init_resp.json()["reference"]
    raw = json.dumps({"event": "charge.success", "data": {"reference": ref, "amount": 20000}}).encode("utf-8")
    sig = hmac.new(b"test_secret", raw, hashlib.sha512).hexdigest()
    client.post(
        "/payments/webhooks/paystack",
        content=raw,
        headers={"X-Paystack-Signature": sig, "Content-Type": "application/json"},
    )

    rx_resp = client.post(
        "/payments/prescriptions/settle",
        json={
            "patient_user_id": "patient-2",
            "pharmacy_user_id": "pharm-1",
            "prescription_ref": "RX-55",
            "idempotency_key": "idem-rx-55",
            "total_ghs": "100.00",
            "commission_rate": "0.10",
        },
    )
    assert rx_resp.status_code == 200
    data = rx_resp.json()
    assert Decimal(str(data["commission_amount"])) == Decimal("10.00")
    assert Decimal(str(data["net_payout_amount"])) == Decimal("90.00")
