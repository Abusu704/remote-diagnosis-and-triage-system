from decimal import Decimal, ROUND_HALF_UP
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from payments.gateway import PaymentGateway
from payments.models import (
    EntryDirection,
    EntryType,
    LedgerEntry,
    PaymentStatus,
    PaymentTransaction,
    PayoutRecord,
    PayoutStatus,
    Wallet,
    WalletStatus,
)


def _quantize_ghs(amount: Decimal) -> Decimal:
    return Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def get_or_create_wallet(db: Session, user_id: str, currency: str = "GHS") -> Wallet:
    wallet = db.execute(select(Wallet).where(Wallet.user_id == user_id)).scalar_one_or_none()
    if wallet:
        return wallet
    wallet = Wallet(user_id=user_id, currency=currency, balance=Decimal("0.00"))
    db.add(wallet)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        wallet = db.execute(select(Wallet).where(Wallet.user_id == user_id)).scalar_one()
    return wallet


def _apply_ledger_entry(
    db: Session,
    *,
    wallet: Wallet,
    reference: str,
    idempotency_key: str,
    entry_type: EntryType,
    direction: EntryDirection,
    amount: Decimal,
    description: str,
) -> LedgerEntry:
    existing = db.execute(
        select(LedgerEntry).where(LedgerEntry.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing:
        return existing

    if wallet.status != WalletStatus.ACTIVE:
        raise ValueError(f"Wallet for {wallet.user_id} is not active.")

    amt = _quantize_ghs(amount)
    current_balance = _quantize_ghs(wallet.balance)

    if direction == EntryDirection.CREDIT:
        new_balance = _quantize_ghs(current_balance + amt)
    else:
        if current_balance < amt:
            raise ValueError("Insufficient wallet balance.")
        new_balance = _quantize_ghs(current_balance - amt)

    wallet.balance = new_balance
    entry = LedgerEntry(
        wallet_id=wallet.id,
        reference=reference,
        idempotency_key=idempotency_key,
        entry_type=entry_type,
        direction=direction,
        amount=amt,
        balance_after=new_balance,
        description=description,
    )
    db.add(entry)
    db.flush()
    return entry


async def initialize_topup(
    db: Session,
    *,
    gateway: PaymentGateway,
    user_id: str,
    email: str,
    amount_ghs: Decimal,
    idempotency_key: str,
    channel: str = "mobile_money",
) -> PaymentTransaction:
    existing = db.execute(
        select(PaymentTransaction).where(PaymentTransaction.idempotency_key == idempotency_key)
    ).scalar_one_or_none()
    if existing:
        return existing

    get_or_create_wallet(db, user_id=user_id)
    amt = _quantize_ghs(amount_ghs)
    reference = f"TX-{uuid.uuid4().hex[:14].upper()}"
    channels = ["mobile_money"] if channel == "mobile_money" else ["card", "mobile_money"]

    init_res = await gateway.initialize_topup(
        email=email,
        amount_ghs=amt,
        reference=reference,
        channels=channels,
    )

    tx = PaymentTransaction(
        user_id=user_id,
        provider=init_res.provider,
        reference=reference,
        idempotency_key=idempotency_key,
        channel=channel,
        amount=amt,
        currency="GHS",
        status=PaymentStatus.PENDING,
        authorization_url=init_res.authorization_url,
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


def settle_topup_webhook(
    db: Session,
    *,
    reference: str,
    paid_amount_ghs: Decimal | None = None,
    event_status: str = "success",
) -> PaymentTransaction:
    tx = db.execute(
        select(PaymentTransaction).where(PaymentTransaction.reference == reference)
    ).scalar_one_or_none()
    if not tx:
        raise LookupError(f"Unknown payment reference: {reference}")

    if tx.status == PaymentStatus.SUCCEEDED:
        return tx

    if event_status != "success":
        tx.status = PaymentStatus.FAILED
        db.commit()
        db.refresh(tx)
        return tx

    credit_amount = _quantize_ghs(paid_amount_ghs if paid_amount_ghs is not None else tx.amount)
    wallet = get_or_create_wallet(db, user_id=tx.user_id, currency=tx.currency)

    _apply_ledger_entry(
        db,
        wallet=wallet,
        reference=tx.reference,
        idempotency_key=f"topup:{tx.reference}",
        entry_type=EntryType.TOPUP,
        direction=EntryDirection.CREDIT,
        amount=credit_amount,
        description=f"Wallet top-up via {tx.provider} ({tx.channel})",
    )
    tx.status = PaymentStatus.SUCCEEDED
    db.commit()
    db.refresh(tx)
    return tx


def settle_consultation(
    db: Session,
    *,
    patient_user_id: str,
    gp_user_id: str,
    consultation_ref: str,
    idempotency_key: str,
    fee_ghs: Decimal = Decimal("50.00"),
    gp_payout_ghs: Decimal = Decimal("50.00"),
) -> dict:
    fee = _quantize_ghs(fee_ghs)
    gp_payout = _quantize_ghs(gp_payout_ghs)
    platform_cut = _quantize_ghs(max(Decimal("0.00"), fee - gp_payout))

    patient_wallet = get_or_create_wallet(db, user_id=patient_user_id)
    gp_wallet = get_or_create_wallet(db, user_id=gp_user_id)
    platform_wallet = get_or_create_wallet(db, user_id="platform_treasury")

    _apply_ledger_entry(
        db,
        wallet=patient_wallet,
        reference=consultation_ref,
        idempotency_key=f"{idempotency_key}:patient_debit",
        entry_type=EntryType.CONSULTATION_CHARGE,
        direction=EntryDirection.DEBIT,
        amount=fee,
        description=f"Consultation charge ({consultation_ref})",
    )
    _apply_ledger_entry(
        db,
        wallet=gp_wallet,
        reference=consultation_ref,
        idempotency_key=f"{idempotency_key}:gp_credit",
        entry_type=EntryType.GP_PAYOUT,
        direction=EntryDirection.CREDIT,
        amount=gp_payout,
        description=f"GP consultation payout ({consultation_ref})",
    )
    if platform_cut > Decimal("0.00"):
        _apply_ledger_entry(
            db,
            wallet=platform_wallet,
            reference=consultation_ref,
            idempotency_key=f"{idempotency_key}:platform_credit",
            entry_type=EntryType.PLATFORM_COMMISSION,
            direction=EntryDirection.CREDIT,
            amount=platform_cut,
            description=f"Platform consultation margin ({consultation_ref})",
        )

    payout_ref = f"PO-GP-{consultation_ref}"
    existing_payout = db.execute(
        select(PayoutRecord).where(PayoutRecord.reference == payout_ref)
    ).scalar_one_or_none()
    if not existing_payout:
        db.add(
            PayoutRecord(
                recipient_id=gp_user_id,
                recipient_type="gp",
                reference=payout_ref,
                source_reference=consultation_ref,
                gross_amount=fee,
                commission_amount=platform_cut,
                net_amount=gp_payout,
                currency="GHS",
                status=PayoutStatus.PENDING,
            )
        )

    db.commit()
    return {
        "reference": consultation_ref,
        "status": "settled",
        "patient_balance": patient_wallet.balance,
        "recipient_balance": gp_wallet.balance,
        "gross_amount": fee,
        "commission_amount": platform_cut,
        "net_payout_amount": gp_payout,
    }


def settle_prescription(
    db: Session,
    *,
    patient_user_id: str,
    pharmacy_user_id: str,
    prescription_ref: str,
    idempotency_key: str,
    total_ghs: Decimal,
    commission_rate: Decimal = Decimal("0.10"),
) -> dict:
    gross = _quantize_ghs(total_ghs)
    commission = _quantize_ghs(gross * Decimal(str(commission_rate)))
    net_pharmacy = _quantize_ghs(gross - commission)

    patient_wallet = get_or_create_wallet(db, user_id=patient_user_id)
    pharmacy_wallet = get_or_create_wallet(db, user_id=pharmacy_user_id)
    platform_wallet = get_or_create_wallet(db, user_id="platform_treasury")

    _apply_ledger_entry(
        db,
        wallet=patient_wallet,
        reference=prescription_ref,
        idempotency_key=f"{idempotency_key}:patient_debit",
        entry_type=EntryType.CONSULTATION_CHARGE,
        direction=EntryDirection.DEBIT,
        amount=gross,
        description=f"Prescription order ({prescription_ref})",
    )
    _apply_ledger_entry(
        db,
        wallet=pharmacy_wallet,
        reference=prescription_ref,
        idempotency_key=f"{idempotency_key}:pharmacy_credit",
        entry_type=EntryType.PHARMACY_PAYOUT,
        direction=EntryDirection.CREDIT,
        amount=net_pharmacy,
        description=f"Pharmacy net payout ({prescription_ref})",
    )
    if commission > Decimal("0.00"):
        _apply_ledger_entry(
            db,
            wallet=platform_wallet,
            reference=prescription_ref,
            idempotency_key=f"{idempotency_key}:commission_credit",
            entry_type=EntryType.PLATFORM_COMMISSION,
            direction=EntryDirection.CREDIT,
            amount=commission,
            description=f"Pharmacy commission ({prescription_ref})",
        )

    payout_ref = f"PO-PH-{prescription_ref}"
    existing_payout = db.execute(
        select(PayoutRecord).where(PayoutRecord.reference == payout_ref)
    ).scalar_one_or_none()
    if not existing_payout:
        db.add(
            PayoutRecord(
                recipient_id=pharmacy_user_id,
                recipient_type="pharmacy",
                reference=payout_ref,
                source_reference=prescription_ref,
                gross_amount=gross,
                commission_amount=commission,
                net_amount=net_pharmacy,
                currency="GHS",
                status=PayoutStatus.PENDING,
            )
        )

    db.commit()
    return {
        "reference": prescription_ref,
        "status": "settled",
        "patient_balance": patient_wallet.balance,
        "recipient_balance": pharmacy_wallet.balance,
        "gross_amount": gross,
        "commission_amount": commission,
        "net_payout_amount": net_pharmacy,
    }
