
from telegram import LabeledPrice
from telegram.ext import (
    ConversationHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
)

from design import brand_message
from tip_service import create_pending_tip


ENTER_TIP_AMOUNT = 1


async def tip_start(update, context):
    query = update.callback_query
    await query.answer()

    await query.edit_message_text(
        brand_message(
            "SUPPORT MILK MAID",
            "Thank you for wanting to support MILK MAID!\n\n"
            "You can send any amount of Telegram Stars you choose.\n\n"
            "Your contribution is voluntary and separate "
            "from subscriptions, gifts and referral rewards.\n\n"
            "Enter the number of Stars you would like to send.\n\n"
            "Minimum: 1 Star",
        )
    )

    return ENTER_TIP_AMOUNT


async def tip_enter_amount(update, context):
    message = update.effective_message
    entered_amount = (message.text or "").strip()

    if not entered_amount.isdigit():
        await message.reply_text(
            brand_message(
                "INVALID AMOUNT",
                "Please enter a whole number of Stars.\n\n"
                "For example: 50",
            )
        )
        return ENTER_TIP_AMOUNT

    amount = int(entered_amount)

    if amount < 1:
        await message.reply_text(
            brand_message(
                "INVALID AMOUNT",
                "The minimum contribution is 1 Star.",
            )
        )
        return ENTER_TIP_AMOUNT

    try:
        tip = await create_pending_tip(
            telegram_id=update.effective_user.id,
            amount=amount,
        )

    except ValueError as error:
        await message.reply_text(
            brand_message("TIP NOT READY", str(error))
        )
        return ConversationHandler.END

    except Exception:
        await message.reply_text(
            brand_message(
                "TIP ERROR",
                "We couldn't prepare your contribution. "
                "Please try again later.",
            )
        )
        return ConversationHandler.END

    try:
        await context.bot.send_invoice(
            chat_id=message.chat_id,
            title="MILK MAID — Voluntary Support",
            description=(
                f"Your voluntary contribution of {amount} Telegram Stars "
                "to support MILK MAID."
            ),
            payload=f"tip:{tip['tip_id']}",
            provider_token="",
            currency="XTR",
            prices=[
                LabeledPrice(
                    label="MILK MAID Support",
                    amount=amount,
                )
            ],
        )

        await message.reply_text(
            brand_message(
                "YOUR SUPPORT",
                f"Contribution: {amount} Stars\n\n"
                "Complete the Stars payment above to send your support.\n\n"
                "Thank you for supporting MILK MAID!",
            )
        )

    except Exception:
        await message.reply_text(
            brand_message(
                "INVOICE ERROR",
                "We couldn't create your Stars payment invoice. "
                "Please try again later.",
            )
        )

    return ConversationHandler.END


async def tip_cancel(update, context):
    await update.effective_message.reply_text(
        brand_message(
            "SUPPORT CANCELLED",
            "No contribution was made. You can support MILK MAID "
            "whenever you wish.",
        )
    )

    return ConversationHandler.END


def tip_conversation_handler():
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(
                tip_start,
                pattern=r"^tip:start$",
            )
        ],
        states={
            ENTER_TIP_AMOUNT: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    tip_enter_amount,
                )
            ],
        },
        fallbacks=[
            MessageHandler(
                filters.COMMAND,
                tip_cancel,
            )
        ],
        allow_reentry=True,
    )
