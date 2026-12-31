from decimal import Decimal
import json
from typing import Generator

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal
from payments.gateway import get_gateway, verify_paystack_signature
from payments.models import LedgerEntry
from payments.schemas import (
    ConsultationSettleRequest,
    LedgerEntryResponse,
    PrescriptionSettleRequest,
    SettlementResponse,
    TopupInitRequest,
    TopupInitResponse,
    WalletResponse,
)
from payments.service import (
    get_or_create_wallet,
    initialize_topup,
    settle_consultation,
    settle_prescription,
    settle_topup_webhook,
)

router = APIRouter(prefix="/payments", tags=["Payments & Wallet"])


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.post("/wallets/{user_id}", response_model=WalletResponse, status_code=status.HTTP_201_CREATED)
def create_or_get_wallet(user_id: str, db: Session = Depends(get_db)):
    wallet = get_or_create_wallet(db, user_id=user_id)
    db.commit()
    db.refresh(wallet)
    return wallet


@router.get("/wallets/{user_id}", response_model=WalletResponse)
def read_wallet(user_id: str, db: Session = Depends(get_db)):
    wallet = get_or_create_wallet(db, user_id=user_id)
    db.commit()
    db.refresh(wallet)
    return wallet


@router.post("/topup/initialize", response_model=TopupInitResponse)
async def topup_initialize(payload: TopupInitRequest, db: Session = Depends(get_db)):
    gateway = get_gateway()
    tx = await initialize_topup(
        db,
        gateway=gateway,
        user_id=payload.user_id,
        email=payload.email,
        amount_ghs=payload.amount_ghs,
        idempotency_key=payload.idempotency_key,
        channel=payload.channel,
    )
    return TopupInitResponse(
        reference=tx.reference,
        authorization_url=tx.authorization_url or "",
        provider=tx.provider,
        status=tx.status.value,
    )


@router.post("/webhooks/paystack")
async def paystack_webhook(
    request: Request,
    x_paystack_signature: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    raw_body = await request.body()
    if not verify_paystack_signature(raw_body, x_paystack_signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Paystack signature.")

    payload = json.loads(raw_body.decode("utf-8"))
    event = payload.get("event", "")
    data = payload.get("data", {})
    reference = data.get("reference")
    if not reference:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing payment reference.")

    amount_pesewas = data.get("amount")
    paid_amount = (Decimal(str(amount_pesewas)) / Decimal("100")) if amount_pesewas is not None else None
    event_status = "success" if event == "charge.success" else "failed"

    try:
        tx = settle_topup_webhook(
            db,
            reference=reference,
            paid_amount_ghs=paid_amount,
            event_status=event_status,
        )
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return {"reference": tx.reference, "status": tx.status.value}


@router.post("/consultations/settle", response_model=SettlementResponse)
def consultation_settle(payload: ConsultationSettleRequest, db: Session = Depends(get_db)):
    try:
        result = settle_consultation(
            db,
            patient_user_id=payload.patient_user_id,
            gp_user_id=payload.gp_user_id,
            consultation_ref=payload.consultation_ref,
            idempotency_key=payload.idempotency_key,
            fee_ghs=payload.fee_ghs,
            gp_payout_ghs=payload.gp_payout_ghs,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return SettlementResponse(**result)


@router.post("/prescriptions/settle", response_model=SettlementResponse)
def prescription_settle(payload: PrescriptionSettleRequest, db: Session = Depends(get_db)):
    try:
        result = settle_prescription(
            db,
            patient_user_id=payload.patient_user_id,
            pharmacy_user_id=payload.pharmacy_user_id,
            prescription_ref=payload.prescription_ref,
            idempotency_key=payload.idempotency_key,
            total_ghs=payload.total_ghs,
            commission_rate=payload.commission_rate,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return SettlementResponse(**result)


@router.get("/ledger/{user_id}", response_model=list[LedgerEntryResponse])
def read_ledger(user_id: str, db: Session = Depends(get_db)):
    wallet = get_or_create_wallet(db, user_id=user_id)
    entries = db.execute(
        select(LedgerEntry)
        .where(LedgerEntry.wallet_id == wallet.id)
        .order_by(LedgerEntry.created_at.desc())
    ).scalars().all()
    return entries
