
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select

from config import settings
from database import SessionLocal
from models import (
    Member,
    ReferralEarning,
    ReferralWithdrawal,
    ReferralWithdrawalItem,
)
from withdrawal_notification_service import notify_withdrawal_status


STARS_PER_RAND = Decimal("5")


def authorized(user_id: int) -> bool:
    return user_id == settings.OWNER_ID


async def withdrawals_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Access denied.")
        return

    async with SessionLocal() as session:
        result = await session.execute(
            select(ReferralWithdrawal, Member.telegram_id)
            .join(Member, ReferralWithdrawal.member_id == Member.id)
            .where(
                ReferralWithdrawal.status.in_(["pending", "approved"])
            )
            .order_by(ReferralWithdrawal.requested_at.asc())
        )
        records = result.all()

    if not records:
        await update.effective_message.reply_text(
            "No outstanding withdrawal requests."
        )
        return

    lines = ["❤️ WITHDRAWAL REQUESTS\n"]

    for withdrawal, telegram_id in records:
        zar = (
            f"R{withdrawal.zar_amount:.2f}"
            if withdrawal.zar_amount is not None
            else "Not calculated"
        )

        lines.append(
            f"Request ID: {withdrawal.id}\n"
            f"Member: {telegram_id}\n"
            f"Stars: {withdrawal.stars_amount}\n"
            f"ZAR payout: {zar}\n"
            f"Status: {withdrawal.status}\n"
        )

    await update.effective_message.reply_text("\n".join(lines))


async def approve_withdrawal_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Access denied.")
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            "Usage: /approve_withdrawal ID\n"
            "Example: /approve_withdrawal 12"
        )
        return

    try:
        withdrawal_id = int(context.args[0])
        if withdrawal_id <= 0:
            raise ValueError
    except ValueError:
        await update.effective_message.reply_text(
            "Please provide a valid withdrawal ID."
        )
        return

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(ReferralWithdrawal)
                .where(ReferralWithdrawal.id == withdrawal_id)
                .with_for_update()
            )
            withdrawal = result.scalar_one_or_none()

            if withdrawal is None:
                message = "Withdrawal request not found."
                approved = False
            elif withdrawal.status != "pending":
                message = (
                    f"Cannot approve this request. "
                    f"Current status: {withdrawal.status}"
                )
                approved = False
            else:
                zar_amount = (
                    Decimal(withdrawal.stars_amount) / STARS_PER_RAND
                )

                withdrawal.zar_amount = zar_amount
                withdrawal.status = "approved"
                withdrawal.reviewed_at = datetime.now(timezone.utc)

                message = (
                    f"❤️ Withdrawal #{withdrawal.id} approved!\n\n"
                    f"Stars: {withdrawal.stars_amount}\n"
                    f"ZAR payout: R{zar_amount:.2f}\n\n"
                    "Send this amount manually.\n"
                    "After payment, use:\n"
                    f"/paid_withdrawal {withdrawal.id} REFERENCE"
                )
                approved = True

    await update.effective_message.reply_text(message)

    if approved:
        await notify_withdrawal_status(
            context.bot,
            withdrawal_id,
        )


async def reject_withdrawal_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Access denied.")
        return

    if not context.args:
        await update.effective_message.reply_text(
            "Usage: /reject_withdrawal ID reason"
        )
        return

    try:
        withdrawal_id = int(context.args[0])
        if withdrawal_id <= 0:
            raise ValueError
    except ValueError:
        await update.effective_message.reply_text(
            "Please provide a valid withdrawal ID."
        )
        return

    reason = " ".join(context.args[1:]).strip() or "No reason provided."
    rejected = False

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(ReferralWithdrawal)
                .where(ReferralWithdrawal.id == withdrawal_id)
                .with_for_update()
            )
            withdrawal = result.scalar_one_or_none()

            if withdrawal is None:
                message = "Withdrawal request not found."

            elif withdrawal.status not in ("pending", "approved"):
                message = (
                    f"Cannot reject this request. "
                    f"Current status: {withdrawal.status}"
                )

            else:
                items_result = await session.execute(
                    select(ReferralWithdrawalItem)
                    .where(
                        ReferralWithdrawalItem.withdrawal_id
                        == withdrawal.id
                    )
                )
                items = items_result.scalars().all()

                for item in items:
                    earning_result = await session.execute(
                        select(ReferralEarning)
                        .where(
                            ReferralEarning.id == item.earning_id
                        )
                        .with_for_update()
                    )
                    earning = earning_result.scalar_one_or_none()

                    if earning is None or earning.status != "reserved":
                        raise ValueError(
                            "Withdrawal earnings are not reserved correctly."
                        )

                    earning.status = "pending"

                withdrawal.status = "rejected"
                withdrawal.admin_note = reason
                withdrawal.reviewed_at = datetime.now(timezone.utc)
                withdrawal.zar_amount = None

                message = (
                    f"Withdrawal #{withdrawal.id} rejected.\n"
                    "Reserved Stars have been returned to the "
                    "member's available balance."
                )
                rejected = True

    await update.effective_message.reply_text(message)

    if rejected:
        await notify_withdrawal_status(
            context.bot,
            withdrawal_id,
        )


async def paid_withdrawal_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text("⛔ Access denied.")
        return

    if len(context.args) != 2:
        await update.effective_message.reply_text(
            "Usage: /paid_withdrawal ID PAYMENT_REFERENCE"
        )
        return

    try:
        withdrawal_id = int(context.args[0])
        if withdrawal_id <= 0:
            raise ValueError
    except ValueError:
        await update.effective_message.reply_text(
            "Please provide a valid withdrawal ID."
        )
        return

    payment_reference = context.args[1].strip()

    if not payment_reference:
        await update.effective_message.reply_text(
            "A payment reference is required."
        )
        return

    paid = False

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(ReferralWithdrawal)
                .where(ReferralWithdrawal.id == withdrawal_id)
                .with_for_update()
            )
            withdrawal = result.scalar_one_or_none()

            if withdrawal is None:
                message = "Withdrawal request not found."

            elif withdrawal.status != "approved":
                message = (
                    "Only approved withdrawals can be marked as paid."
                )

            elif withdrawal.zar_amount is None:
                message = "This withdrawal has no approved ZAR amount."

            else:
                items_result = await session.execute(
                    select(ReferralWithdrawalItem)
                    .where(
                        ReferralWithdrawalItem.withdrawal_id
                        == withdrawal.id
                    )
                )
                items = items_result.scalars().all()

                if not items:
                    raise ValueError(
                        "No earnings are linked to this withdrawal."
                    )

                for item in items:
                    earning_result = await session.execute(
                        select(ReferralEarning)
                        .where(
                            ReferralEarning.id == item.earning_id
                        )
                        .with_for_update()
                    )
                    earning = earning_result.scalar_one_or_none()

                    if earning is None or earning.status != "reserved":
                        raise ValueError(
                            "Withdrawal earnings are not reserved correctly."
                        )

                    earning.status = "paid_out"

                withdrawal.status = "paid"
                withdrawal.payment_reference = payment_reference
                withdrawal.paid_at = datetime.now(timezone.utc)

                message = (
                    f"❤️ Withdrawal #{withdrawal.id} marked as paid!\n\n"
                    f"Stars settled: {withdrawal.stars_amount}\n"
                    f"ZAR paid: R{withdrawal.zar_amount:.2f}\n"
                    f"Reference: {payment_reference}"
                )
                paid = True

    await update.effective_message.reply_text(message)

    if paid:
        await notify_withdrawal_status(
            context.bot,
            withdrawal_id,
        )
