
from datetime import datetime, timezone

from sqlalchemy import select, func

from config import settings
from database import SessionLocal
from models import Member, Subscription


def authorized(user_id):
    return user_id == settings.OWNER_ID


async def subscribers_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Access denied.")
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
            "No registered members yet."
        )
        return

    lines = ["❤️ LATEST MEMBERS\n"]

    for member in members:
        name = member.first_name or "Unknown"
        username = (
            f"@{member.username}"
            if member.username else "No username"
        )

        lines.append(
            f"ID: {member.telegram_id}\n"
            f"Name: {name}\n"
            f"Username: {username}\n"
        )

    await update.effective_message.reply_text("\n".join(lines))


async def stats_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Access denied.")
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
        "📊 MILK MAID STATISTICS\n\n"
        f"Registered members: {total or 0}\n"
        f"Active subscriptions: {active or 0}\n"
        f"Blocked members: {blocked or 0}"
    )


async def member_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Access denied.")
        return

    if not context.args:
        await update.effective_message.reply_text(
            "Usage: /member TELEGRAM_ID"
        )
        return

    try:
        telegram_id = int(context.args[0])
    except ValueError:
        await update.effective_message.reply_text(
            "Please provide a valid Telegram ID."
        )
        return

    async with SessionLocal() as session:
        result = await session.execute(
            select(Member).where(
                Member.telegram_id == telegram_id
            )
        )
        member = result.scalar_one_or_none()

        if member is None:
            await update.effective_message.reply_text(
                "Member not found."
            )
            return

        result = await session.execute(
            select(Subscription)
            .where(Subscription.member_id == member.id)
            .order_by(Subscription.expires_at.desc())
        )
        subscriptions = result.scalars().all()

        lines = [
            "👤 MEMBER DETAILS",
            "",
            f"Telegram ID: {member.telegram_id}",
            f"Name: {member.first_name or 'Unknown'}",
            f"Username: @{member.username or 'None'}",
            f"Blocked: {'Yes' if member.is_blocked else 'No'}",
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
                f"{subscription.package_days} days | "
                f"{'Active' if active else 'Inactive'}\n"
                f"Expires: {expiry.strftime('%d %b %Y %H:%M UTC')}"
            )

    await update.effective_message.reply_text(
        "\n".join(lines)
    )
