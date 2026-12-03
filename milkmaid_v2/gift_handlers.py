
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
)
from telegram.ext import (
    ConversationHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from config import settings
from design import brand_message
from gift_service import create_pending_gift


SELECT_PACKAGE, ENTER_RECIPIENT = range(2)


def gift_package_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "7 DAYS — 100 STARS",
                callback_data="gift:package:7",
            )
        ],
        [
            InlineKeyboardButton(
                "30 DAYS — 300 STARS",
                callback_data="gift:package:30",
            )
        ],
        [
            InlineKeyboardButton(
                "⌂ BACK TO HOME",
                callback_data="home:back",
            )
        ],
    ])


async def gift_start(update, context):
    query = update.callback_query
    await query.answer()

    context.user_data.pop("gift_package_days", None)

    await query.edit_message_text(
        brand_message(
            "GIFT A SUBSCRIPTION",
            "Give someone access to MILK MAID.\n\n"
            "Choose the subscription duration you want to gift.",
        ),
        reply_markup=gift_package_keyboard(),
    )

    return SELECT_PACKAGE


async def gift_select_package(update, context):
    query = update.callback_query
    await query.answer()

    try:
        package_days = int(query.data.rsplit(":", 1)[1])
    except (ValueError, IndexError):
        await query.edit_message_text(
            brand_message("ERROR", "Invalid gift package.")
        )
        return ConversationHandler.END

    prices = {
        7: settings.SUBSCRIPTION_7_DAY_STARS,
        30: settings.SUBSCRIPTION_30_DAY_STARS,
    }

    if package_days not in prices:
        await query.edit_message_text(
            brand_message("ERROR", "Invalid gift package.")
        )
        return ConversationHandler.END

    context.user_data["gift_package_days"] = package_days

    await query.edit_message_text(
        brand_message(
            "RECIPIENT DETAILS",
            f"You selected a {package_days}-day gift.\n\n"
            "Send the recipient's Telegram username "
            "beginning with @, or their numeric Telegram ID.\n\n"
            "The recipient must have opened MILK MAID "
            "and pressed START before you can send a gift.",
        )
    )

    return ENTER_RECIPIENT


async def gift_enter_recipient(update, context):
    message = update.effective_message
    package_days = context.user_data.get("gift_package_days")

    if package_days not in (7, 30):
        await message.reply_text(
            brand_message(
                "GIFT ERROR",
                "Please start the gift process again.",
            )
        )
        return ConversationHandler.END

    recipient_identifier = (message.text or "").strip()

    try:
        gift = await create_pending_gift(
            sender_telegram_id=update.effective_user.id,
            recipient_identifier=recipient_identifier,
            package_days=package_days,
        )

    except ValueError as error:
        await message.reply_text(
            brand_message("GIFT NOT READY", str(error))
        )
        return ENTER_RECIPIENT

    except Exception:
        await message.reply_text(
            brand_message(
                "GIFT ERROR",
                "We couldn't prepare this gift. Please try again.",
            )
        )
        return ConversationHandler.END

    try:
        await context.bot.send_invoice(
            chat_id=message.chat_id,
            title=f"MILK MAID — {package_days} Day Gift",
            description=(
                f"A {package_days}-day MILK MAID subscription "
                f"gift for {gift['recipient_name']}."
            ),
            payload=f"gift:{gift['gift_id']}",
            provider_token="",
            currency="XTR",
            prices=[
                LabeledPrice(
                    label=f"{package_days} Day Gift Subscription",
                    amount=gift["amount"],
                )
            ],
        )

        await message.reply_text(
            brand_message(
                "GIFT READY",
                f"Recipient: {gift['recipient_name']}\n"
                f"Duration: {package_days} days\n"
                f"Price: {gift['amount']} Stars\n\n"
                "Complete the Stars payment above to send the gift.",
            )
        )

    except Exception:
        await message.reply_text(
            brand_message(
                "INVOICE ERROR",
                "We couldn't create the payment invoice. "
                "Please contact support before trying again.",
            )
        )

    context.user_data.pop("gift_package_days", None)

    return ConversationHandler.END


async def gift_cancel(update, context):
    context.user_data.pop("gift_package_days", None)

    await update.effective_message.reply_text(
        brand_message(
            "GIFT CANCELLED",
            "You can start again whenever you're ready.",
        )
    )

    return ConversationHandler.END


def gift_conversation_handler():
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(
                gift_start,
                pattern=r"^gift:start$",
            )
        ],
        states={
            SELECT_PACKAGE: [
                CallbackQueryHandler(
                    gift_select_package,
                    pattern=r"^gift:package:(7|30)$",
                )
            ],
            ENTER_RECIPIENT: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    gift_enter_recipient,
                )
            ],
        },
        fallbacks=[
            MessageHandler(
                filters.COMMAND,
                gift_cancel,
            )
        ],
        allow_reentry=True,
    )
