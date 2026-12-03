
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.ext import ContextTypes

from member_service import register_member, get_member
from subscription_service import get_active_subscription
from payment_handlers import send_subscription_invoice
from referral_service import register_referral
from referral_handlers import referral_handler
from content_handlers import content_home_handler


def home_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "SUBSCRIPTION",
                callback_data="home:subscription",
            ),
            InlineKeyboardButton(
                "DISPLAY CONTENT",
                callback_data="home:content",
            ),
        ],
        [
            InlineKeyboardButton(
                "REFERRALS & GIFTS",
                callback_data="home:referrals",
            ),
            InlineKeyboardButton(
                "LOCKED PREMIUM VIDEOS",
                callback_data="content:locked",
            ),
        ],
    ])


def subscription_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "7 DAYS — 100 STARS",
                callback_data="buy:7",
            ),
        ],
        [
            InlineKeyboardButton(
                "30 DAYS — 300 STARS",
                callback_data="buy:30",
            ),
        ],
        [
            InlineKeyboardButton(
                "MY SUBSCRIPTION",
                callback_data="my_subscription",
            ),
        ],
        [
            InlineKeyboardButton(
                "BACK TO HOME",
                callback_data="home:back",
            ),
        ],
    ])


async def start_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    user = update.effective_user

    existing_member = await get_member(user.id)
    await register_member(user)

    if existing_member is None and context.args:
        referral_code = context.args[0]

        if referral_code.startswith("ref_"):
            try:
                referrer_id = int(referral_code[4:])

                await register_referral(
                    referrer_telegram_id=referrer_id,
                    referred_telegram_id=user.id,
                )
            except ValueError:
                pass

    await update.effective_message.reply_text(
        "MILK MAID\n\n"
        "Your premium experience starts here.\n\n"
        "Choose an option below:",
        reply_markup=home_keyboard(),
    )


async def menu_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "home:subscription":
        await query.message.reply_text(
            "SUBSCRIPTION PACKAGES\n\n"
            "Choose your preferred package:",
            reply_markup=subscription_keyboard(),
        )

    elif data == "home:content":
        await content_home_handler(update, context)

    elif data == "home:referrals":
        await referral_handler(update, context)

    elif data == "home:back":
        await query.message.reply_text(
            "MILK MAID\n\n"
            "Choose an option below:",
            reply_markup=home_keyboard(),
        )

    elif data.startswith("buy:"):
        try:
            package_days = int(data.split(":")[1])
        except (ValueError, IndexError):
            return

        if package_days not in (7, 30):
            await query.message.reply_text(
                "That subscription option is unavailable."
            )
            return

        await send_subscription_invoice(
            chat_id=query.message.chat_id,
            context=context,
            package_days=package_days,
        )

    elif data == "my_referrals":
        await referral_handler(update, context)

    elif data == "my_subscription":
        subscription = await get_active_subscription(
            query.from_user.id
        )

        if subscription is None:
            await query.message.reply_text(
                "You don't currently have an active subscription."
            )
            return

        expiry = subscription.expires_at.strftime(
            "%d %B %Y, %H:%M UTC"
        )

        await query.message.reply_text(
            "Your subscription is active!\n\n"
            f"Package: {subscription.package_days} days\n"
            f"Expires: {expiry}"
        )
