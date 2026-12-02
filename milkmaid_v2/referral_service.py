
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import (
    Member,
    Referral,
    ReferralEarning,
    Payment,
)


COMMISSION_PERCENT = 10


async def register_referral(
    referrer_telegram_id: int,
    referred_telegram_id: int,
):
    if referrer_telegram_id == referred_telegram_id:
        return False

    async with SessionLocal() as session:
        referrer_result = await session.execute(
            select(Member).where(
                Member.telegram_id == referrer_telegram_id
            )
        )
        referrer = referrer_result.scalar_one_or_none()

        referred_result = await session.execute(
            select(Member).where(
                Member.telegram_id == referred_telegram_id
            )
        )
        referred = referred_result.scalar_one_or_none()

        if not referrer or not referred:
            return False

        existing = await session.execute(
            select(Referral).where(
                Referral.referred_member_id == referred.id
            )
        )

        if existing.scalar_one_or_none():
            return False

        referral = Referral(
            referrer_id=referrer.id,
            referred_member_id=referred.id,
        )

        session.add(referral)

        try:
            await session.commit()
            return True
        except IntegrityError:
            await session.rollback()
            return False


async def record_referral_commission(payment_id: int):
    async with SessionLocal() as session:
        payment_result = await session.execute(
            select(Payment).where(
                Payment.id == payment_id,
                Payment.status == "paid",
            )
        )
        payment = payment_result.scalar_one_or_none()

        if not payment:
            return False

        referral_result = await session.execute(
            select(Referral).where(
                Referral.referred_member_id == payment.member_id
            )
        )
        referral = referral_result.scalar_one_or_none()

        if not referral:
            return False

        existing = await session.execute(
            select(ReferralEarning).where(
                ReferralEarning.payment_id == payment.id
            )
        )

        if existing.scalar_one_or_none():
            return False

        commission = payment.amount * COMMISSION_PERCENT // 100

        earning = ReferralEarning(
            referral_id=referral.id,
            payment_id=payment.id,
            amount=commission,
            currency=payment.currency,
            commission_percent=COMMISSION_PERCENT,
            status="pending",
        )

        session.add(earning)

        try:
            await session.commit()
            return True
        except IntegrityError:
            await session.rollback()
            return False
