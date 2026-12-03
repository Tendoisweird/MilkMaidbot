
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import (
    ContentPurchase,
    GiftSubscription,
    Member,
    Payment,
    Tip,
)


async def create_pending_tip(telegram_id: int, amount: int):
    """Create a pending voluntary Stars tip."""

    if not isinstance(amount, int) or isinstance(amount, bool) or amount < 1:
        raise ValueError("Enter a valid amount of at least 1 Star.")

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(Member)
                .where(Member.telegram_id == telegram_id)
                .with_for_update()
            )
            member = result.scalar_one_or_none()

            if member is None:
                raise ValueError("Please register using /start first.")

            tip = Tip(
                member_id=member.id,
                amount=amount,
                currency="XTR",
                status="pending",
            )
            session.add(tip)
            await session.flush()

            tip_id = tip.id

    return {"tip_id": tip_id, "amount": amount}


async def cancel_pending_tip(tip_id: int, telegram_id: int):
    """Cancel an unpaid tip belonging to this user."""

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(Tip)
                .join(Member, Tip.member_id == Member.id)
                .where(
                    Tip.id == tip_id,
                    Tip.status == "pending",
                    Member.telegram_id == telegram_id,
                )
                .with_for_update()
            )

            tip = result.scalar_one_or_none()

            if tip is None:
                return False

            tip.status = "cancelled"
            return True


async def process_tip_payment(
    tip_id: int,
    telegram_id: int,
    successful_payment,
):
    """Validate and record a successful Stars tip exactly once."""

    if successful_payment.currency != "XTR":
        raise ValueError("Invalid payment currency.")

    charge_id = successful_payment.telegram_payment_charge_id
    if not charge_id:
        raise ValueError("Missing Telegram payment reference.")

    try:
        async with SessionLocal() as session:
            async with session.begin():
                result = await session.execute(
                    select(Tip)
                    .where(Tip.id == tip_id)
                    .with_for_update()
                )
                tip = result.scalar_one_or_none()

                if tip is None or tip.status != "pending":
                    return False

                if (
                    tip.currency != "XTR"
                    or tip.amount != successful_payment.total_amount
                ):
                    raise ValueError("Tip amount does not match.")

                member_result = await session.execute(
                    select(Member).where(
                        Member.id == tip.member_id,
                        Member.telegram_id == telegram_id,
                    )
                )
                member = member_result.scalar_one_or_none()

                if member is None:
                    raise ValueError("Tip sender does not match.")

                duplicate_checks = [
                    await session.execute(
                        select(Payment.id).where(
                            Payment.reference == charge_id
                        )
                    ),
                    await session.execute(
                        select(ContentPurchase.id).where(
                            ContentPurchase.telegram_charge_id == charge_id
                        )
                    ),
                    await session.execute(
                        select(GiftSubscription.id).where(
                            GiftSubscription.telegram_charge_id == charge_id
                        )
                    ),
                    await session.execute(
                        select(Tip.id).where(
                            Tip.telegram_charge_id == charge_id
                        )
                    ),
                ]

                if any(
                    result.scalar_one_or_none() is not None
                    for result in duplicate_checks
                ):
                    return False

                tip.telegram_charge_id = charge_id
                tip.status = "paid"

                return {
                    "tip_id": tip.id,
                    "amount": tip.amount,
                    "telegram_id": member.telegram_id,
                }

    except IntegrityError:
        return False
