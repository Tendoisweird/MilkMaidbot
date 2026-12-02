
import logging

from sqlalchemy import select

from database import SessionLocal
from models import Member, ReferralWithdrawal


logger = logging.getLogger(__name__)


async def notify_withdrawal_status(bot, withdrawal_id: int):
    async with SessionLocal() as session:
        result = await session.execute(
            select(ReferralWithdrawal, Member.telegram_id)
            .join(
                Member,
                ReferralWithdrawal.member_id == Member.id,
            )
            .where(ReferralWithdrawal.id == withdrawal_id)
        )

        record = result.one_or_none()

    if record is None:
        logger.error(
            "Withdrawal %s not found for notification.",
            withdrawal_id,
        )
        return False

    withdrawal, telegram_id = record

    if withdrawal.status == "approved":
        message = (
            "❤️ YOUR WITHDRAWAL WAS APPROVED!\n\n"
            f"Stars: {withdrawal.stars_amount}\n"
            f"ZAR payout: R{withdrawal.zar_amount:.2f}\n\n"
            "Your payment is being processed."
        )

    elif withdrawal.status == "rejected":
        message = (
            "Your withdrawal request was rejected.\n\n"
            f"Reason: {withdrawal.admin_note or 'No reason provided.'}\n\n"
            "Your reserved referral earnings have been returned "
            "to your available balance."
        )

    elif withdrawal.status == "paid":
        message = (
            "❤️ YOUR REFERRAL WITHDRAWAL HAS BEEN PAID!\n\n"
            f"Stars settled: {withdrawal.stars_amount}\n"
            f"Amount received: R{withdrawal.zar_amount:.2f}\n"
            f"Payment reference: {withdrawal.payment_reference}\n\n"
            "Thank you for being part of MILK MAID!"
        )

    else:
        return False

    try:
        await bot.send_message(
            chat_id=telegram_id,
            text=message,
        )
        return True

    except Exception:
        logger.exception(
            "Could not notify member %s about withdrawal %s",
            telegram_id,
            withdrawal_id,
        )
        return False
