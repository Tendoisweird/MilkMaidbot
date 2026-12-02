
from sqlalchemy import select, func

from config import settings
from database import SessionLocal
from models import Payment, Member


def authorized(user_id):
    return user_id == settings.OWNER_ID


async def payments_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Access denied.")
        return

    async with SessionLocal() as session:
        result = await session.execute(
            select(Payment, Member.telegram_id)
            .join(Member, Payment.member_id == Member.id)
            .order_by(Payment.created_at.desc())
            .limit(15)
        )

        records = result.all()

    if not records:
        await update.effective_message.reply_text(
            "No payment records found."
        )
        return

    lines = ["💳 RECENT PAYMENTS\n"]

    for payment, telegram_id in records:
        lines.append(
            f"Member: {telegram_id}\n"
            f"Amount: {payment.amount} {payment.currency}\n"
            f"Package: {payment.package_days} days\n"
            f"Method: {payment.payment_method}\n"
            f"Status: {payment.status}\n"
            f"Date: {payment.created_at.strftime('%d %b %Y')}\n"
        )

    await update.effective_message.reply_text(
        "\n".join(lines)
    )


async def revenue_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Access denied.")
        return

    async with SessionLocal() as session:
        total_payments = await session.scalar(
            select(func.count(Payment.id)).where(
                Payment.status == "paid"
            )
        )

        stars = await session.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.status == "paid",
                Payment.currency == "XTR",
            )
        )

        zar = await session.scalar(
            select(func.coalesce(func.sum(Payment.amount), 0)).where(
                Payment.status == "paid",
                Payment.currency == "ZAR",
            )
        )

    await update.effective_message.reply_text(
        "📊 PAYMENT REPORT\n\n"
        f"Successful payments: {total_payments or 0}\n"
        f"Stars collected: {stars or 0} XTR\n"
        f"Recorded ZAR payments: R{zar or 0}"
    )
