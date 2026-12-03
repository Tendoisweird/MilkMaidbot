
from sqlalchemy import select, func

from config import settings
from database import SessionLocal
from models import Payment, Member
from design import brand_message


def authorized(user_id):
    return user_id == settings.OWNER_ID


async def payments_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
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
            brand_message("RECENT PAYMENTS", "No payment records found.")
        )
        return

    lines = []

    for payment, telegram_id in records:
        lines.append(
            f"MEMBER: {telegram_id}\n"
            f"AMOUNT: {payment.amount} {payment.currency}\n"
            f"PACKAGE: {payment.package_days} DAYS\n"
            f"METHOD: {payment.payment_method}\n"
            f"STATUS: {payment.status.upper()}\n"
            f"DATE: {payment.created_at.strftime('%d %b %Y')}"
        )

    await update.effective_message.reply_text(
        brand_message("RECENT PAYMENTS", "\n\n".join(lines))
    )


async def revenue_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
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
        brand_message(
            "PAYMENT REPORT",
            f"SUCCESSFUL PAYMENTS: {total_payments or 0}\n"
            f"STARS COLLECTED: {stars or 0} XTR\n"
            f"RECORDED ZAR PAYMENTS: R{zar or 0}",
        )
    )
