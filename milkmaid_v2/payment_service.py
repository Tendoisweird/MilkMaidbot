
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from config import settings
from database import SessionLocal
from models import Member, Payment, Subscription
from referral_service import record_referral_commission


logger = logging.getLogger(__name__)


async def process_star_payment(
    telegram_id: int,
    package_days: int,
    successful_payment,
):
    prices = {
        7: settings.SUBSCRIPTION_7_DAY_STARS,
        30: settings.SUBSCRIPTION_30_DAY_STARS,
    }

    if package_days not in prices:
        raise ValueError("Invalid subscription package")

    if successful_payment.currency != "XTR":
        raise ValueError("Invalid payment currency")

    if successful_payment.total_amount != prices[package_days]:
        raise ValueError("Incorrect payment amount")

    charge_id = successful_payment.telegram_payment_charge_id

    if not charge_id:
        raise ValueError("Missing Telegram payment charge ID")

    payment_id = None

    try:
        async with SessionLocal() as session:
            async with session.begin():
                result = await session.execute(
                    select(Member)
                    .where(Member.telegram_id == telegram_id)
                    .with_for_update()
                )

                member = result.scalar_one_or_none()

                if member is None:
                    raise ValueError("Member not found")

                existing = await session.execute(
                    select(Payment).where(
                        Payment.reference == charge_id
                    )
                )

                if existing.scalar_one_or_none():
                    return False

                now = datetime.now(timezone.utc)

                result = await session.execute(
                    select(Subscription)
                    .where(
                        Subscription.member_id == member.id,
                        Subscription.is_active.is_(True),
                        Subscription.expires_at > now,
                    )
                    .order_by(Subscription.expires_at.desc())
                    .with_for_update()
                )

                current = result.scalars().first()

                queued = current is not None

                starts_at = current.expires_at if queued else now

                expires_at = starts_at + timedelta(
                    days=package_days
                )

                if current:
                    current.is_active = False

                payment = Payment(
                    member_id=member.id,
                    amount=successful_payment.total_amount,
                    package_days=package_days,
                    currency="XTR",
                    payment_method="telegram_stars",
                    reference=charge_id,
                    status="paid",
                )

                subscription = Subscription(
                    member_id=member.id,
                    package_days=package_days,
                    starts_at=starts_at,
                    expires_at=expires_at,
                    is_active=True,
                )

                session.add_all([payment, subscription])

                await session.flush()
                payment_id = payment.id

    except IntegrityError:
        logger.warning(
            "Duplicate Telegram payment charge rejected: %s",
            charge_id,
        )
        return False

    try:
        await record_referral_commission(payment_id)
    except Exception:
        logger.exception(
            "Could not record referral commission for payment %s",
            payment_id,
        )

    return {
        "queued": queued,
        "starts_at": starts_at,
        "expires_at": expires_at,
    }
