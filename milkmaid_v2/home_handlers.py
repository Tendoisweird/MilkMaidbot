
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


def home_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "7 Days — 100 Stars",
                callback_data="buy:7",
            ),
        ],
        [
            InlineKeyboardButton(
                "30 Days — 300 Stars",
                callback_data="buy:30",
            ),
        ],
        [
            InlineKeyboardButton(
                "My Subscription",
                callback_data="my_subscription",
            ),
        ],
        [
            InlineKeyboardButton(
                "❤️ My Referrals",
                callback_data="my_referrals",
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
        "❤️ Welcome to MILK MAID ❤️\n\n"
        "Your premium experience starts here.\n\n"
        "Choose a subscription package below:",
        reply_markup=home_keyboard(),
    )


async def menu_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()

    if query.data.startswith("buy:"):
        package_days = int(query.data.split(":")[1])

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

    elif query.data == "my_referrals":
        await referral_handler(update, context)

    elif query.data == "my_subscription":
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
            "❤️ Your subscription is active!\n\n"
            f"Package: {subscription.package_days} days\n"
            f"Expires: {expiry}"
        )
