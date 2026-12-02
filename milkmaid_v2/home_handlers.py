
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.ext import ContextTypes

from member_service import register_member
from subscription_service import get_active_subscription
from payment_handlers import send_subscription_invoice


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
    ])


async def start_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    user = update.effective_user
    await register_member(user)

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
