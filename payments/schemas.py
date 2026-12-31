from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class WalletResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    currency: str
    balance: Decimal
    status: str


class TopupInitRequest(BaseModel):
    user_id: str = Field(min_length=1, max_length=64)
    email: str = Field(min_length=3, max_length=160)
    amount_ghs: Decimal = Field(gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    idempotency_key: str = Field(min_length=4, max_length=128)
    channel: str = Field(default="mobile_money", max_length=32)


class TopupInitResponse(BaseModel):
    reference: str
    authorization_url: str
    provider: str
    status: str


class ConsultationSettleRequest(BaseModel):
    patient_user_id: str = Field(min_length=1, max_length=64)
    gp_user_id: str = Field(min_length=1, max_length=64)
    consultation_ref: str = Field(min_length=1, max_length=128)
    idempotency_key: str = Field(min_length=4, max_length=128)
    fee_ghs: Decimal = Field(default=Decimal("50.00"), gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    gp_payout_ghs: Decimal = Field(default=Decimal("50.00"), ge=Decimal("0.00"), max_digits=12, decimal_places=2)


class PrescriptionSettleRequest(BaseModel):
    patient_user_id: str = Field(min_length=1, max_length=64)
    pharmacy_user_id: str = Field(min_length=1, max_length=64)
    prescription_ref: str = Field(min_length=1, max_length=128)
    idempotency_key: str = Field(min_length=4, max_length=128)
    total_ghs: Decimal = Field(gt=Decimal("0.00"), max_digits=12, decimal_places=2)
    commission_rate: Decimal = Field(default=Decimal("0.10"), ge=Decimal("0.00"), le=Decimal("0.50"))


class LedgerEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    reference: str
    entry_type: str
    direction: str
    amount: Decimal
    balance_after: Decimal
    description: str | None
    created_at: datetime


class SettlementResponse(BaseModel):
    reference: str
    status: str
    patient_balance: Decimal
    recipient_balance: Decimal
    gross_amount: Decimal
    commission_amount: Decimal
    net_payout_amount: Decimal
