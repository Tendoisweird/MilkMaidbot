
import logging
from decimal import Decimal

from sqlalchemy import select
from telegram import Update
from telegram.ext import ContextTypes

from config import settings
from database import SessionLocal
from models import Member, ReferralWithdrawal
from withdrawal_service import request_withdrawal


logger = logging.getLogger(__name__)


async def withdraw_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    user = update.effective_user

    success, message = await request_withdrawal(user.id)

    await update.effective_message.reply_text(message)

    if not success:
        return

    try:
        async with SessionLocal() as session:
            result = await session.execute(
                select(ReferralWithdrawal)
                .join(
                    Member,
                    ReferralWithdrawal.member_id == Member.id,
                )
                .where(
                    Member.telegram_id == user.id,
                    ReferralWithdrawal.status == "pending",
                )
                .order_by(
                    ReferralWithdrawal.requested_at.desc(),
                    ReferralWithdrawal.id.desc(),
                )
                .limit(1)
            )

            withdrawal = result.scalar_one_or_none()

            if withdrawal is None:
                return

            withdrawal_id = withdrawal.id
            stars = withdrawal.stars_amount
            zar = Decimal(stars) / Decimal("5")

        await context.bot.send_message(
            chat_id=settings.OWNER_ID,
            text=(
                "🔔 NEW MILK MAID WITHDRAWAL REQUEST\n\n"
                f"Request ID: #{withdrawal_id}\n"
                f"Member: {user.full_name}\n"
                f"Telegram ID: {user.id}\n"
                f"Stars: {stars}\n"
                f"Estimated payout: R{zar:.2f}\n"
                "Status: Pending approval\n\n"
                "Use:\n"
                "/withdrawals\n\n"
                f"Approve: /approve_withdrawal {withdrawal_id}\n"
                f"Reject: /reject_withdrawal {withdrawal_id} reason"
            ),
        )

    except Exception:
        logger.exception(
            "Could not notify admin about withdrawal from user %s",
            user.id,
        )
