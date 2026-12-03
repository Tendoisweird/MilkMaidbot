
from datetime import datetime, timezone

from sqlalchemy import select, func

from config import settings
from database import SessionLocal
from models import Member, Subscription, Payment
from design import brand_message


def is_admin(user_id: int) -> bool:
    return user_id == settings.OWNER_ID


async def admin_handler(update, context):
    user = update.effective_user

    if not is_admin(user.id):
        await update.effective_message.reply_text(
            brand_message(
                "ACCESS DENIED",
                "You are not authorized to use this command.",
            )
        )
        return

    now = datetime.now(timezone.utc)

    async with SessionLocal() as session:
        total_members = await session.scalar(
            select(func.count(Member.id))
        )

        active_subscriptions = await session.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.is_active.is_(True),
                Subscription.expires_at > now,
            )
        )

        expired_subscriptions = await session.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.expires_at <= now
            )
        )

        total_payments = await session.scalar(
            select(func.count(Payment.id)).where(
                Payment.status == "paid"
            )
        )

        total_stars = await session.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.status == "paid",
                Payment.currency == "XTR",
            )
        )

    await update.effective_message.reply_text(
        brand_message(
            "ADMIN DASHBOARD",
            (
                "BUSINESS OVERVIEW\n\n"
                f"REGISTERED MEMBERS: {total_members or 0}\n\n"
                f"ACTIVE SUBSCRIPTIONS: "
                f"{active_subscriptions or 0}\n\n"
                f"EXPIRED SUBSCRIPTIONS: "
                f"{expired_subscriptions or 0}\n\n"
                f"SUCCESSFUL PAYMENTS: {total_payments or 0}\n\n"
                f"STARS COLLECTED: {total_stars or 0}\n\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "ADMIN COMMANDS\n\n"
                "/subscribers — Member list\n"
                "/stats — Member statistics\n"
                "/payments — Payment history\n"
                "/revenue — Revenue report\n"
                "/withdrawals — Withdrawal requests\n"
                "/addcontent — Upload premium content"
            ),
        )
    )
