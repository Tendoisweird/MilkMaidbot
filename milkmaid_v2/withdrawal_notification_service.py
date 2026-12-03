
import logging

from sqlalchemy import select

from database import SessionLocal
from models import Member, ReferralWithdrawal
from design import brand_message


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
        message = brand_message(
            "WITHDRAWAL APPROVED",
            f"REQUEST: #{withdrawal.id}\n"
            f"STARS: {withdrawal.stars_amount}\n"
            f"ZAR PAYOUT: R{withdrawal.zar_amount:.2f}\n\n"
            "Your payment is being processed.",
        )

    elif withdrawal.status == "rejected":
        message = brand_message(
            "WITHDRAWAL REJECTED",
            f"REQUEST: #{withdrawal.id}\n"
            f"REASON: {withdrawal.admin_note or 'No reason provided.'}\n\n"
            "Your reserved referral earnings have been "
            "returned to your available balance.",
        )

    elif withdrawal.status == "paid":
        message = brand_message(
            "WITHDRAWAL PAID",
            f"REQUEST: #{withdrawal.id}\n"
            f"STARS SETTLED: {withdrawal.stars_amount}\n"
            f"AMOUNT RECEIVED: R{withdrawal.zar_amount:.2f}\n"
            f"PAYMENT REFERENCE: {withdrawal.payment_reference}\n\n"
            "Thank you for being part of MILK MAID.",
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
