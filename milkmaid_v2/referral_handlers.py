
from decimal import Decimal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select, func

from database import SessionLocal
from models import Member, Referral, ReferralEarning
from design import brand_message


STARS_PER_RAND = Decimal("5")
MINIMUM_WITHDRAWAL_STARS = 500


def stars_to_zar(stars):
    return Decimal(stars) / STARS_PER_RAND


async def referral_handler(update, context):
    user_id = update.effective_user.id

    async with SessionLocal() as session:
        member_result = await session.execute(
            select(Member).where(
                Member.telegram_id == user_id
            )
        )
        member = member_result.scalar_one_or_none()

        if not member:
            await update.effective_message.reply_text(
                brand_message(
                    "ACCOUNT REQUIRED",
                    "Please use /start first.",
                )
            )
            return

        referrals = await session.scalar(
            select(func.count(Referral.id)).where(
                Referral.referrer_id == member.id
            )
        )

        balances = {}

        for status in ("pending", "reserved", "paid_out"):
            balances[status] = await session.scalar(
                select(
                    func.coalesce(
                        func.sum(ReferralEarning.amount), 0
                    )
                )
                .join(
                    Referral,
                    ReferralEarning.referral_id == Referral.id,
                )
                .where(
                    Referral.referrer_id == member.id,
                    ReferralEarning.currency == "XTR",
                    ReferralEarning.status == status,
                )
            ) or 0

    bot_username = (await context.bot.get_me()).username
    referral_link = (
        f"https://t.me/{bot_username}?start=ref_{user_id}"
    )

    available = balances["pending"]
    reserved = balances["reserved"]
    paid_out = balances["paid_out"]

    message = brand_message(
        "REFERRALS & REWARDS",
        (
            f"SUCCESSFUL REFERRALS: {referrals or 0}\n\n"
            "AVAILABLE BALANCE\n"
            f"{available} Stars  |  R{stars_to_zar(available):.2f}\n\n"
            "PENDING WITHDRAWAL\n"
            f"{reserved} Stars  |  R{stars_to_zar(reserved):.2f}\n\n"
            "ALREADY PAID OUT\n"
            f"{paid_out} Stars  |  R{stars_to_zar(paid_out):.2f}\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "WITHDRAWAL INFORMATION\n\n"
            "Minimum: 500 Stars (R100)\n"
            "Conversion: 5 Stars = R1\n"
            "Payout currency: ZAR\n\n"
            "YOUR PERSONAL REFERRAL LINK\n"
            f"{referral_link}\n\n"
            "Share your link and earn 10% "
            "of qualifying subscription payments."
        ),
    )

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "OPEN REFERRAL LINK",
                url=referral_link,
            ),
        ],
        [
            InlineKeyboardButton(
                "REQUEST WITHDRAWAL",
                callback_data="referral:withdraw",
            ),
        ],
        [
            InlineKeyboardButton(
                "⌂ BACK TO HOME",
                callback_data="home:back",
            ),
        ],
    ])

    await update.effective_message.reply_text(
        message,
        reply_markup=keyboard,
    )
