
from datetime import datetime, timezone

from sqlalchemy import select, func

from config import settings
from database import SessionLocal
from models import Member, Subscription
from design import brand_message


def authorized(user_id):
    return user_id == settings.OWNER_ID


async def subscribers_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
        return

    async with SessionLocal() as session:
        result = await session.execute(
            select(Member)
            .order_by(Member.joined_at.desc())
            .limit(20)
        )
        members = result.scalars().all()

    if not members:
        await update.effective_message.reply_text(
            brand_message("LATEST MEMBERS", "No registered members yet.")
        )
        return

    lines = []

    for member in members:
        name = member.first_name or "Unknown"
        username = f"@{member.username}" if member.username else "No username"

        lines.append(
            f"ID: {member.telegram_id}\n"
            f"Name: {name}\n"
            f"Username: {username}"
        )

    await update.effective_message.reply_text(
        brand_message("LATEST MEMBERS", "\n\n".join(lines))
    )


async def stats_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
        return

    now = datetime.now(timezone.utc)

    async with SessionLocal() as session:
        total = await session.scalar(
            select(func.count(Member.id))
        )

        active = await session.scalar(
            select(func.count(Subscription.id)).where(
                Subscription.is_active.is_(True),
                Subscription.expires_at > now,
            )
        )

        blocked = await session.scalar(
            select(func.count(Member.id)).where(
                Member.is_blocked.is_(True)
            )
        )

    await update.effective_message.reply_text(
        brand_message(
            "MILK MAID STATISTICS",
            f"REGISTERED MEMBERS: {total or 0}\n"
            f"ACTIVE SUBSCRIPTIONS: {active or 0}\n"
            f"BLOCKED MEMBERS: {blocked or 0}",
        )
    )


async def member_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
        return

    if not context.args:
        await update.effective_message.reply_text(
            brand_message("MEMBER LOOKUP", "Usage: /member TELEGRAM_ID")
        )
        return

    try:
        telegram_id = int(context.args[0])
    except ValueError:
        await update.effective_message.reply_text(
            brand_message("INVALID ID", "Please provide a valid Telegram ID.")
        )
        return

    async with SessionLocal() as session:
        result = await session.execute(
            select(Member).where(Member.telegram_id == telegram_id)
        )
        member = result.scalar_one_or_none()

        if member is None:
            await update.effective_message.reply_text(
                brand_message("MEMBER LOOKUP", "Member not found.")
            )
            return

        result = await session.execute(
            select(Subscription)
            .where(Subscription.member_id == member.id)
            .order_by(Subscription.expires_at.desc())
        )
        subscriptions = result.scalars().all()

        lines = [
            f"TELEGRAM ID: {member.telegram_id}",
            f"NAME: {member.first_name or 'Unknown'}",
            f"USERNAME: @{member.username or 'None'}",
            f"BLOCKED: {'YES' if member.is_blocked else 'NO'}",
            "",
            "SUBSCRIPTION HISTORY",
        ]

        if not subscriptions:
            lines.append("No subscriptions found.")

        for subscription in subscriptions:
            expiry = subscription.expires_at

            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)

            active = (
                subscription.is_active
                and expiry > datetime.now(timezone.utc)
            )

            lines.append(
                f"{subscription.package_days} DAYS — "
                f"{'ACTIVE' if active else 'INACTIVE'}\n"
                f"EXPIRES: {expiry.strftime('%d %b %Y %H:%M UTC')}"
            )

    await update.effective_message.reply_text(
        brand_message("MEMBER DETAILS", "\n\n".join(lines))
    )
