
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from config import settings
from database import SessionLocal
from models import (
    Member,
    Subscription,
    Payment,
    ContentPurchase,
    GiftSubscription,
)


def get_gift_prices():
    return {
        7: settings.SUBSCRIPTION_7_DAY_STARS,
        30: settings.SUBSCRIPTION_30_DAY_STARS,
    }


async def find_gift_recipient(identifier):
    """Find a registered recipient by Telegram ID or username."""

    identifier = identifier.strip()

    async with SessionLocal() as session:
        if identifier.startswith("@"):
            username = identifier[1:].strip().lower()

            if not username:
                return None

            result = await session.execute(
                select(Member).where(
                    func.lower(Member.username) == username
                )
            )

        elif identifier.isdigit():
            result = await session.execute(
                select(Member).where(
                    Member.telegram_id == int(identifier)
                )
            )

        else:
            return None

        return result.scalar_one_or_none()


async def create_pending_gift(
    sender_telegram_id: int,
    recipient_identifier: str,
    package_days: int,
):
    """Create a pending gift after validating sender and recipient."""

    prices = get_gift_prices()

    if package_days not in prices:
        raise ValueError("Invalid gift package.")

    recipient_identifier = recipient_identifier.strip()

    async with SessionLocal() as session:
        async with session.begin():
            sender_result = await session.execute(
                select(Member)
                .where(Member.telegram_id == sender_telegram_id)
                .with_for_update()
            )
            sender = sender_result.scalar_one_or_none()

            if sender is None:
                raise ValueError("Please register with /start first.")

            if recipient_identifier.startswith("@"):
                username = recipient_identifier[1:].strip().lower()

                if not username:
                    raise ValueError("Enter a valid username.")

                recipient_result = await session.execute(
                    select(Member)
                    .where(func.lower(Member.username) == username)
                    .with_for_update()
                )

            elif recipient_identifier.isdigit():
                recipient_result = await session.execute(
                    select(Member)
                    .where(
                        Member.telegram_id == int(recipient_identifier)
                    )
                    .with_for_update()
                )

            else:
                raise ValueError(
                    "Enter a Telegram username beginning with @ "
                    "or a numeric Telegram ID."
                )

            recipient = recipient_result.scalar_one_or_none()

            if recipient is None:
                raise ValueError(
                    "This recipient has not registered with MILK MAID. "
                    "Ask them to open the bot and press START first."
                )

            if recipient.id == sender.id:
                raise ValueError(
                    "You cannot send a gift subscription to yourself."
                )

            gift = GiftSubscription(
                sender_member_id=sender.id,
                recipient_member_id=recipient.id,
                package_days=package_days,
                amount=prices[package_days],
                currency="XTR",
                status="pending",
            )

            session.add(gift)
            await session.flush()

            gift_details = {
                "gift_id": gift.id,
                "amount": gift.amount,
                "package_days": gift.package_days,
                "recipient_telegram_id": recipient.telegram_id,
                "recipient_name": recipient.first_name or "MILK MAID member",
                "recipient_username": recipient.username,
            }

    return gift_details


async def process_gift_payment(
    gift_id: int,
    sender_telegram_id: int,
    successful_payment,
):
    """Validate payment and activate or queue the gifted subscription."""

    if successful_payment.currency != "XTR":
        raise ValueError("Invalid payment currency.")

    charge_id = successful_payment.telegram_payment_charge_id

    if not charge_id:
        raise ValueError("Missing Telegram payment reference.")

    result_data = None

    try:
        async with SessionLocal() as session:
            async with session.begin():
                gift_result = await session.execute(
                    select(GiftSubscription)
                    .where(GiftSubscription.id == gift_id)
                    .with_for_update()
                )
                gift = gift_result.scalar_one_or_none()

                if gift is None:
                    raise ValueError("Gift not found.")

                if gift.status != "pending":
                    return False

                if gift.currency != "XTR":
                    raise ValueError("Invalid gift currency.")

                if gift.amount != successful_payment.total_amount:
                    raise ValueError("Incorrect gift payment amount.")

                sender_result = await session.execute(
                    select(Member)
                    .where(
                        Member.telegram_id == sender_telegram_id
                    )
                    .with_for_update()
                )
                sender = sender_result.scalar_one_or_none()

                if (
                    sender is None
                    or sender.id != gift.sender_member_id
                ):
                    raise ValueError("Gift sender does not match.")

                recipient_result = await session.execute(
                    select(Member)
                    .where(
                        Member.id == gift.recipient_member_id
                    )
                    .with_for_update()
                )
                recipient = recipient_result.scalar_one_or_none()

                if recipient is None:
                    raise ValueError("Gift recipient not found.")

                # Reject a charge already used by another payment type.
                duplicate_payment = await session.execute(
                    select(Payment.id).where(
                        Payment.reference == charge_id
                    )
                )

                duplicate_content = await session.execute(
                    select(ContentPurchase.id).where(
                        ContentPurchase.telegram_charge_id == charge_id
                    )
                )

                duplicate_gift = await session.execute(
                    select(GiftSubscription.id).where(
                        GiftSubscription.telegram_charge_id == charge_id
                    )
                )

                if (
                    duplicate_payment.scalar_one_or_none() is not None
                    or duplicate_content.scalar_one_or_none() is not None
                    or duplicate_gift.scalar_one_or_none() is not None
                ):
                    return False

                now = datetime.now(timezone.utc)

                subscription_result = await session.execute(
                    select(Subscription)
                    .where(
                        Subscription.member_id == recipient.id,
                        Subscription.is_active.is_(True),
                        Subscription.expires_at > now,
                    )
                    .order_by(Subscription.expires_at.desc())
                    .with_for_update()
                )

                current = subscription_result.scalars().first()

                starts_at = current.expires_at if current else now
                expires_at = starts_at + timedelta(
                    days=gift.package_days
                )

                if current:
                    current.is_active = False

                subscription = Subscription(
                    member_id=recipient.id,
                    package_days=gift.package_days,
                    starts_at=starts_at,
                    expires_at=expires_at,
                    is_active=True,
                )

                session.add(subscription)

                gift.telegram_charge_id = charge_id
                gift.starts_at = starts_at
                gift.expires_at = expires_at
                gift.status = "paid"

                result_data = {
                    "gift_id": gift.id,
                    "package_days": gift.package_days,
                    "amount": gift.amount,
                    "sender_telegram_id": sender.telegram_id,
                    "recipient_telegram_id": recipient.telegram_id,
                    "recipient_name": recipient.first_name or "MILK MAID member",
                    "queued": current is not None,
                    "starts_at": starts_at,
                    "expires_at": expires_at,
                }

    except IntegrityError:
        return False

    return result_data
