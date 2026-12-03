
from decimal import Decimal

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select, func

from database import SessionLocal
from models import (
    Member,
    Referral,
    ReferralEarning,
    ReferralMonthlyBonus,
)
from design import brand_message


STARS_PER_RAND = Decimal("5")
MINIMUM_WITHDRAWAL_STARS = 500


def stars_to_zar(stars):
    return Decimal(stars) / STARS_PER_RAND


async def referral_handler(update, context):
    user_id = update.effective_user.id

    async with SessionLocal() as session:
        member_result = await session.execute(
            select(Member).where(Member.telegram_id == user_id)
        )
        member = member_result.scalar_one_or_none()

        if not member:
            await update.effective_message.reply_text(
                brand_message("ACCOUNT REQUIRED", "Please use /start first.")
            )
            return

        referrals = await session.scalar(
            select(func.count(Referral.id)).where(
                Referral.referrer_id == member.id
            )
        ) or 0

        earnings_balances = {}
        bonus_balances = {}

        for status in ("pending", "reserved", "paid_out"):
            earnings_balances[status] = await session.scalar(
                select(func.coalesce(func.sum(ReferralEarning.amount), 0))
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

            bonus_balances[status] = await session.scalar(
                select(func.coalesce(func.sum(ReferralMonthlyBonus.amount), 0))
                .where(
                    ReferralMonthlyBonus.member_id == member.id,
                    ReferralMonthlyBonus.status == status,
                )
            ) or 0

    bot_username = (await context.bot.get_me()).username
    referral_link = f"https://t.me/{bot_username}?start=ref_{user_id}"

    available = (
        earnings_balances["pending"] + bonus_balances["pending"]
    )
    reserved = (
        earnings_balances["reserved"] + bonus_balances["reserved"]
    )
    paid_out = (
        earnings_balances["paid_out"] + bonus_balances["paid_out"]
    )

    message = brand_message(
        "REFERRALS & REWARDS",
        (
            f"SUCCESSFUL REFERRALS: {referrals}\n\n"
            "AVAILABLE BALANCE\n"
            f"{available} Stars  |  R{stars_to_zar(available):.2f}\n"
            f"Includes {bonus_balances['pending']} monthly bonus Stars\n\n"
            "PENDING WITHDRAWAL\n"
            f"{reserved} Stars  |  R{stars_to_zar(reserved):.2f}\n\n"
            "ALREADY PAID OUT\n"
            f"{paid_out} Stars  |  R{stars_to_zar(paid_out):.2f}\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            "WITHDRAWAL INFORMATION\n\n"
            "Minimum: 500 Stars (R100)\n"
            "Conversion: 5 Stars = R1\n"
            "Payout currency: ZAR\n\n"
            "MONTHLY REFERRAL REWARD\n"
            "The top referrer each month receives "
            "10 bonus Stars.\n"
            "Bonus Stars count toward your withdrawal minimum.\n\n"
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
                "GIFT A SUBSCRIPTION",
                callback_data="gift:start",
            ),
        ],
        [
            InlineKeyboardButton(
                "SUPPORT MILK MAID",
                callback_data="tip:start",
            ),
        ],
        [
            InlineKeyboardButton(
                "HELP & INFORMATION",
                callback_data="referral:help",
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


async def referral_help_callback(update, context):
    query = update.callback_query
    await query.answer()

    help_text = (
        "HOW TO GIFT\n\n"
        "1. Select GIFT A SUBSCRIPTION.\n"
        "2. Choose 7 days or 30 days.\n"
        "3. Enter the recipient's @username or numeric Telegram ID.\n"
        "4. Complete the Stars payment.\n\n"
        "The recipient must have opened MILK MAID and pressed START "
        "before you can send a gift.\n\n"
        "HOW TO RECEIVE\n\n"
        "Open MILK MAID and press START. Give the sender your Telegram "
        "username or numeric Telegram ID. When the sender pays, "
        "we will notify you.\n\n"
        "If you already have an active subscription, your gift waits "
        "until your current subscription expires. It will not replace "
        "your existing access.\n\n"
        "WITHDRAW EARNINGS\n\n"
        "Minimum withdrawal: 500 Stars (R100).\n"
        "Conversion rate: 5 earned Stars = R1.\n"
        "Payout currency: South African Rand (ZAR).\n\n"
        "Request a withdrawal when your available balance reaches "
        "the minimum. Your request will be reviewed and paid manually. "
        "Reserved earnings remain pending until the request is processed.\n\n"
        "REWARD RULES\n\n"
        "• Earn 10% of qualifying subscription payments made by "
        "people who joined through your referral link.\n"
        "• The number-one referrer each month receives 10 bonus Stars.\n"
        "• Monthly bonus Stars count toward your withdrawal minimum.\n"
        "• Referral rewards are separate from gift payments.\n"
    )

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "‹ BACK TO REFERRALS",
                callback_data="my_referrals",
            ),
        ],
        [
            InlineKeyboardButton(
                "⌂ BACK TO HOME",
                callback_data="home:back",
            ),
        ],
    ])

    await query.message.reply_text(
        brand_message("HELP & INFORMATION", help_text),
        reply_markup=keyboard,
    )
