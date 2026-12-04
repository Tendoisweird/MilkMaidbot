
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select

from config import settings
from database import SessionLocal
from models import (
    Member,
    ReferralEarning,
    ReferralMonthlyBonus,
    ReferralWithdrawal,
    ReferralWithdrawalItem,
    ReferralWithdrawalBonusItem,
)
from withdrawal_notification_service import notify_withdrawal_status
from design import brand_message


STARS_PER_RAND = Decimal("5")


def authorized(user_id: int) -> bool:
    return user_id == settings.OWNER_ID


async def withdrawals_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
        return

    async with SessionLocal() as session:
        result = await session.execute(
            select(ReferralWithdrawal, Member.telegram_id)
            .join(Member, ReferralWithdrawal.member_id == Member.id)
            .where(ReferralWithdrawal.status.in_(["pending", "approved"]))
            .order_by(ReferralWithdrawal.requested_at.asc())
        )
        records = result.all()

    if not records:
        await update.effective_message.reply_text(
            brand_message(
                "WITHDRAWAL REQUESTS",
                "There are no outstanding withdrawal requests.",
            )
        )
        return

    lines = []

    for withdrawal, telegram_id in records:
        zar = (
            f"R{withdrawal.zar_amount:.2f}"
            if withdrawal.zar_amount is not None
            else "Not calculated"
        )
        lines.append(
            f"REQUEST #{withdrawal.id}\n"
            f"Member: {telegram_id}\n"
            f"Stars: {withdrawal.stars_amount}\n"
            f"ZAR payout: {zar}\n"
            f"Status: {withdrawal.status.upper()}"
        )

    await update.effective_message.reply_text(
        brand_message("WITHDRAWAL REQUESTS", "\n\n".join(lines))
    )


async def approve_withdrawal_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
        return

    if len(context.args) != 1:
        await update.effective_message.reply_text(
            brand_message(
                "APPROVE WITHDRAWAL",
                "Usage: /approve_withdrawal ID\n"
                "Example: /approve_withdrawal 12",
            )
        )
        return

    try:
        withdrawal_id = int(context.args[0])
        if withdrawal_id <= 0:
            raise ValueError
    except ValueError:
        await update.effective_message.reply_text(
            brand_message("INVALID ID", "Enter a valid withdrawal ID.")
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
                    "This request cannot be approved.\n"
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
                    f"WITHDRAWAL #{withdrawal.id} APPROVED\n\n"
                    f"Stars: {withdrawal.stars_amount}\n"
                    f"ZAR payout: R{zar_amount:.2f}\n\n"
                    "Send this amount manually.\n"
                    "After payment, use:\n"
                    f"/paid_withdrawal {withdrawal.id} REFERENCE"
                )
                approved = True

    await update.effective_message.reply_text(
        brand_message("WITHDRAWAL APPROVAL", message)
    )

    if approved:
        await notify_withdrawal_status(context.bot, withdrawal_id)


async def reject_withdrawal_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
        return

    if not context.args:
        await update.effective_message.reply_text(
            brand_message(
                "REJECT WITHDRAWAL",
                "Usage: /reject_withdrawal ID reason",
            )
        )
        return

    try:
        withdrawal_id = int(context.args[0])
        if withdrawal_id <= 0:
            raise ValueError
    except ValueError:
        await update.effective_message.reply_text(
            brand_message("INVALID ID", "Enter a valid withdrawal ID.")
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
                    "This request cannot be rejected.\n"
                    f"Current status: {withdrawal.status}"
                )
            else:
                items_result = await session.execute(
                    select(ReferralWithdrawalItem).where(
                        ReferralWithdrawalItem.withdrawal_id == withdrawal.id
                    )
                )
                items = items_result.scalars().all()

                for item in items:
                    earning_result = await session.execute(
                        select(ReferralEarning)
                        .where(ReferralEarning.id == item.earning_id)
                        .with_for_update()
                    )
                    earning = earning_result.scalar_one_or_none()

                    if earning is None or earning.status != "reserved":
                        raise ValueError(
                            "Withdrawal earnings are not reserved correctly."
                        )
                    earning.status = "pending"

                bonus_items_result = await session.execute(
                    select(ReferralWithdrawalBonusItem).where(
                        ReferralWithdrawalBonusItem.withdrawal_id
                        == withdrawal.id
                    )
                )
                bonus_items = bonus_items_result.scalars().all()

                for item in bonus_items:
                    bonus_result = await session.execute(
                        select(ReferralMonthlyBonus)
                        .where(ReferralMonthlyBonus.id == item.bonus_id)
                        .with_for_update()
                    )
                    bonus = bonus_result.scalar_one_or_none()

                    if bonus is None or bonus.status != "reserved":
                        raise ValueError(
                            "Withdrawal bonus is not reserved correctly."
                        )
                    bonus.status = "pending"

                withdrawal.status = "rejected"
                withdrawal.admin_note = reason
                withdrawal.reviewed_at = datetime.now(timezone.utc)
                withdrawal.zar_amount = None

                message = (
                    f"WITHDRAWAL #{withdrawal.id} REJECTED\n\n"
                    "Reserved referral earnings and bonus Stars have "
                    "been returned to the member's available balance."
                )
                rejected = True

    await update.effective_message.reply_text(
        brand_message("WITHDRAWAL REJECTION", message)
    )

    if rejected:
        await notify_withdrawal_status(context.bot, withdrawal_id)


async def paid_withdrawal_handler(update, context):
    if not authorized(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
        return

    if len(context.args) != 2:
        await update.effective_message.reply_text(
            brand_message(
                "MARK WITHDRAWAL AS PAID",
                "Usage: /paid_withdrawal ID PAYMENT_REFERENCE",
            )
        )
        return

    try:
        withdrawal_id = int(context.args[0])
        if withdrawal_id <= 0:
            raise ValueError
    except ValueError:
        await update.effective_message.reply_text(
            brand_message("INVALID ID", "Enter a valid withdrawal ID.")
        )
        return

    payment_reference = context.args[1].strip()

    if not payment_reference:
        await update.effective_message.reply_text(
            brand_message(
                "MISSING REFERENCE",
                "A payment reference is required.",
            )
        )
        return

    if len(payment_reference) > 150:
        await update.effective_message.reply_text(
            brand_message(
                "INVALID REFERENCE",
                "The payment reference is too long.",
            )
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
                message = "Only approved withdrawals can be marked as paid."
            elif withdrawal.zar_amount is None:
                message = "This withdrawal has no approved ZAR amount."
            else:
                duplicate_result = await session.execute(
                    select(ReferralWithdrawal.id).where(
                        ReferralWithdrawal.payment_reference
                        == payment_reference,
                        ReferralWithdrawal.id != withdrawal_id,
                    ).limit(1)
                )
                duplicate_id = duplicate_result.scalar_one_or_none()

                if duplicate_id is not None:
                    message = (
                        "This payment reference has already been used "
                        f"for withdrawal #{duplicate_id}. "
                        "Use the correct unique payment reference."
                    )
                else:
                    items_result = await session.execute(
                        select(ReferralWithdrawalItem).where(
                            ReferralWithdrawalItem.withdrawal_id
                            == withdrawal.id
                        )
                    )
                    items = items_result.scalars().all()

                    bonus_items_result = await session.execute(
                        select(ReferralWithdrawalBonusItem).where(
                            ReferralWithdrawalBonusItem.withdrawal_id
                            == withdrawal.id
                        )
                    )
                    bonus_items = bonus_items_result.scalars().all()

                    if not items and not bonus_items:
                        raise ValueError(
                            "No earnings or bonuses are linked to this withdrawal."
                        )

                    for item in items:
                        earning_result = await session.execute(
                            select(ReferralEarning)
                            .where(ReferralEarning.id == item.earning_id)
                            .with_for_update()
                        )
                        earning = earning_result.scalar_one_or_none()

                        if earning is None or earning.status != "reserved":
                            raise ValueError(
                                "Withdrawal earnings are not reserved correctly."
                            )
                        earning.status = "paid_out"

                    for item in bonus_items:
                        bonus_result = await session.execute(
                            select(ReferralMonthlyBonus)
                            .where(ReferralMonthlyBonus.id == item.bonus_id)
                            .with_for_update()
                        )
                        bonus = bonus_result.scalar_one_or_none()

                        if bonus is None or bonus.status != "reserved":
                            raise ValueError(
                                "Withdrawal bonus is not reserved correctly."
                            )
                        bonus.status = "paid_out"

                    withdrawal.status = "paid"
                    withdrawal.payment_reference = payment_reference
                    withdrawal.paid_at = datetime.now(timezone.utc)

                    message = (
                        f"WITHDRAWAL #{withdrawal.id} MARKED AS PAID\n\n"
                        f"Stars settled: {withdrawal.stars_amount}\n"
                        f"ZAR paid: R{withdrawal.zar_amount:.2f}\n"
                        f"Reference: {payment_reference}"
                    )
                    paid = True

    await update.effective_message.reply_text(
        brand_message("PAYMENT CONFIRMATION", message)
    )

    if paid:
        await notify_withdrawal_status(context.bot, withdrawal_id)
