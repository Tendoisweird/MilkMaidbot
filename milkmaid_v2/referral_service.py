
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import (
    Member,
    Referral,
    ReferralEarning,
    ReferralMonthlyBonus,
    Payment,
)


logger = logging.getLogger(__name__)

COMMISSION_PERCENT = 10
MONTHLY_REFERRAL_BONUS = 10
SOUTH_AFRICA_TZ = ZoneInfo("Africa/Johannesburg")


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
                Payment.payment_method == "telegram_stars",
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


async def recover_missing_referral_commissions():
    """
    Find paid subscription payments with a referral but no
    corresponding commission, then safely retry recording them.
    """

    async with SessionLocal() as session:
        result = await session.execute(
            select(Payment.id)
            .join(
                Referral,
                Referral.referred_member_id == Payment.member_id,
            )
            .outerjoin(
                ReferralEarning,
                ReferralEarning.payment_id == Payment.id,
            )
            .where(
                Payment.status == "paid",
                Payment.payment_method == "telegram_stars",
                ReferralEarning.id.is_(None),
            )
            .order_by(Payment.id.asc())
            .limit(100)
        )

        payment_ids = result.scalars().all()

    recovered = 0

    for payment_id in payment_ids:
        try:
            recorded = await record_referral_commission(payment_id)

            if recorded:
                recovered += 1

        except Exception:
            logger.exception(
                "Referral commission recovery failed for payment %s",
                payment_id,
            )

    if recovered:
        logger.info(
            "Recovered %s missing referral commissions.",
            recovered,
        )

    return recovered


async def award_monthly_referral_bonus(month_key: str):
    """
    Award one 10-Star bonus to the month's top referrer.

    Counts referrals in the South African calendar month.
    Ties are broken by earliest final referral timestamp,
    then by lower member ID.
    """

    try:
        year, month = map(int, month_key.split("-"))

        if not 1 <= month <= 12:
            raise ValueError

        start_local = datetime(
            year, month, 1,
            tzinfo=SOUTH_AFRICA_TZ,
        )

        if month == 12:
            end_local = datetime(
                year + 1, 1, 1,
                tzinfo=SOUTH_AFRICA_TZ,
            )
        else:
            end_local = datetime(
                year, month + 1, 1,
                tzinfo=SOUTH_AFRICA_TZ,
            )

    except (ValueError, TypeError):
        raise ValueError("Invalid month. Use YYYY-MM.")

    start_utc = start_local.astimezone(timezone.utc)
    end_utc = end_local.astimezone(timezone.utc)

    try:
        async with SessionLocal() as session:
            async with session.begin():

                existing_bonus = await session.execute(
                    select(ReferralMonthlyBonus.id).where(
                        ReferralMonthlyBonus.month_key == month_key
                    )
                )

                if existing_bonus.scalar_one_or_none():
                    return False

                leaderboard = await session.execute(
                    select(
                        Referral.referrer_id,
                        func.count(Referral.id).label(
                            "referral_count"
                        ),
                        func.max(Referral.created_at).label(
                            "reached_at"
                        ),
                    )
                    .where(
                        Referral.created_at >= start_utc,
                        Referral.created_at < end_utc,
                    )
                    .group_by(Referral.referrer_id)
                    .order_by(
                        func.count(Referral.id).desc(),
                        func.max(Referral.created_at).asc(),
                        Referral.referrer_id.asc(),
                    )
                    .limit(1)
                )

                winner = leaderboard.first()

                if winner is None:
                    logger.info(
                        "No referrals recorded for %s. "
                        "No monthly bonus awarded.",
                        month_key,
                    )
                    return False

                bonus = ReferralMonthlyBonus(
                    member_id=winner.referrer_id,
                    month_key=month_key,
                    referral_count=winner.referral_count,
                    amount=MONTHLY_REFERRAL_BONUS,
                    status="pending",
                )

                session.add(bonus)

        logger.info(
            "Monthly referral bonus awarded: month=%s member_id=%s "
            "referrals=%s bonus=%s Stars",
            month_key,
            winner.referrer_id,
            winner.referral_count,
            MONTHLY_REFERRAL_BONUS,
        )

        return True

    except IntegrityError:
        logger.info(
            "Monthly referral bonus for %s was already awarded.",
            month_key,
        )
        return False


async def award_previous_month_referral_bonus():
    now = datetime.now(SOUTH_AFRICA_TZ)

    if now.month == 1:
        previous_year = now.year - 1
        previous_month = 12
    else:
        previous_year = now.year
        previous_month = now.month - 1

    month_key = f"{previous_year:04d}-{previous_month:02d}"

    return await award_monthly_referral_bonus(month_key)
