
import logging
from decimal import Decimal

from sqlalchemy import select
from telegram import Update
from telegram.ext import ContextTypes

from config import settings
from database import SessionLocal
from models import Member, ReferralWithdrawal
from withdrawal_service import request_withdrawal
from design import brand_message


logger = logging.getLogger(__name__)


async def process_withdrawal(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    user = update.effective_user

    success, message = await request_withdrawal(user.id)

    await update.effective_message.reply_text(
        brand_message("WITHDRAWAL REQUEST", message)
    )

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
            text=brand_message(
                "NEW WITHDRAWAL REQUEST",
                f"REQUEST ID: #{withdrawal_id}\n"
                f"MEMBER: {user.full_name}\n"
                f"TELEGRAM ID: {user.id}\n"
                f"STARS: {stars}\n"
                f"ESTIMATED PAYOUT: R{zar:.2f}\n"
                "STATUS: PENDING APPROVAL\n\n"
                "ADMIN ACTIONS\n"
                "/withdrawals\n"
                f"/approve_withdrawal {withdrawal_id}\n"
                f"/reject_withdrawal {withdrawal_id} reason",
            ),
        )

    except Exception:
        logger.exception(
            "Could not notify admin about withdrawal from user %s",
            user.id,
        )


async def withdraw_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    await process_withdrawal(update, context)


async def referral_withdraw_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()
    await process_withdrawal(update, context)
