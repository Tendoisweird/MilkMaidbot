import logging
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
)
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    PreCheckoutQueryHandler, MessageHandler, ContextTypes, filters
)

from config import (
    BOT_TOKEN, STAR_PRICE, SUBSCRIPTION_DAYS, MANUAL_PRICE,
    BANK_NAME, BANK_ACCOUNT_NUMBER, BANK_ACCOUNT_HOLDER, PAYMENT_WHATSAPP,
    validate_config, owner_id, channel_id
)
from database import (
    initialize_database, get_subscriber, get_payment_intent,
    activate_paid_subscription, pending_invite_delivery,
    mark_invite_delivered
)
from renewal import create_stars_invoice, request_manual_payment
from messaging import welcome_text, subscription_text
from scheduler import setup_scheduler
from admin_commands import (
    admin_command, stats_command, subscribers_command, pending_command,
    approve_command, reject_command
)

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)


async def deliver_pending_invite(user, bot, reply_target):
    """Retry delivery for a paid membership whose invite was not delivered."""
    pending = pending_invite_delivery(user.id)
    if not pending:
        return False
    try:
        invite = await bot.create_chat_invite_link(
            chat_id=channel_id(), member_limit=1, name=f"Stars-{user.id}"
        )
        await reply_target.reply_text(
            "Your payment was successful. Here is your private channel invite link:\n"
            + invite.invite_link
        )
        mark_invite_delivered(pending["charge_id"])
        return True
    except Exception as exc:
        logger.exception("Could not deliver pending invite for user %s: %s", user.id, exc)
        try:
            await bot.send_message(
                chat_id=owner_id(),
                text=(
                    "ACTION NEEDED: a Stars payment is recorded, but the invite is still pending.\n"
                    f"User: {user.full_name} (ID {user.id})\n"
                    f"Payment charge: {pending['charge_id']}\n"
                    "The bot will retry when the user opens /start again."
                )
            )
        except Exception:
            logger.exception("Could not notify owner about pending invite delivery")
        return False



async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await deliver_pending_invite(update.effective_user, context.bot, update.effective_message)
    keyboard = [
        [InlineKeyboardButton("My subscription", callback_data="my_subscription")],
        [InlineKeyboardButton(f"Renew with {STAR_PRICE} Stars", callback_data="renew_stars")],
        [InlineKeyboardButton("Request manual renewal", callback_data="manual_renewal")]
    ]
    await update.message.reply_text(
        welcome_text(), reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user = query.from_user

    if query.data == "my_subscription":
        await query.message.reply_text(subscription_text(get_subscriber(user.id)))
        return

    if query.data == "renew_stars":
        payload = create_stars_invoice(user)
        await context.bot.send_invoice(
            chat_id=user.id,
            title="30-day channel membership",
            description="30 days of access to the private channel.",
            payload=payload,
            provider_token="",  # Telegram Stars uses an empty provider token.
            currency="XTR",
            prices=[LabeledPrice("30-day membership", STAR_PRICE)]
        )
        return

    if query.data == "manual_renewal":
        result = request_manual_payment(user)
        payment_instructions = (
            f"MANUAL MEMBERSHIP PAYMENT\n\n"
            f"Amount: R{MANUAL_PRICE}\n"
            f"Bank: {BANK_NAME}\n"
            f"Account number: {BANK_ACCOUNT_NUMBER}\n"
            f"Account holder: {BANK_ACCOUNT_HOLDER}\n\n"
            f"Payment reference: {user.id}\n"
            f"Please use your Telegram ID above as the payment reference so we can identify your payment.\n\n"
            f"After paying, send your proof of payment and Telegram ID to {PAYMENT_WHATSAPP}.\n"
            f"Your membership will be activated after the owner verifies and approves the payment."
        )
        if result == "already_pending":
            await query.message.reply_text(
                "Your manual renewal request is already waiting for the owner.\n\n"
                + payment_instructions
            )
            return
        await query.message.reply_text(payment_instructions)
        try:
            await context.bot.send_message(
                chat_id=owner_id(),
                text=(
                    "New manual renewal request\n"
                    f"Name: {user.full_name}\n"
                    f"Username: @{user.username if user.username else 'not set'}\n"
                    f"Telegram ID: {user.id}\n\n"
                    f"Approve: /approve {user.id}\nReject: /reject {user.id}"
                )
            )
        except Exception as exc:
            logger.warning("Could not notify owner: %s", exc)


async def precheckout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    intent = get_payment_intent(query.invoice_payload)
    valid = (
        intent is not None
        and intent["status"] == "pending"
        and int(intent["user_id"]) == int(query.from_user.id)
        and query.currency == "XTR"
        and int(query.total_amount) == STAR_PRICE
        and int(intent["amount"]) == STAR_PRICE
    )
    if valid:
        await query.answer(ok=True)
    else:
        await query.answer(
            ok=False,
            error_message="This payment request is invalid or has expired. Please start again with /start."
        )


async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.effective_message
    user = update.effective_user
    payment = message.successful_payment

    if payment.currency != "XTR" or int(payment.total_amount) != STAR_PRICE:
        logger.error("Unexpected payment details from user %s", user.id)
        await message.reply_text("Payment details could not be verified. Please contact the owner.")
        return

    result = activate_paid_subscription(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
        payload=payment.invoice_payload,
        charge_id=payment.telegram_payment_charge_id,
        amount=payment.total_amount
    )
    if result == "duplicate":
        delivered = await deliver_pending_invite(user, context.bot, message)
        if not delivered:
            await message.reply_text("This payment has already been recorded. Send /start later to retry invite delivery.")
        return
    if result != "success":
        await message.reply_text(
            "I couldn't match this payment to a valid order. Please contact the owner and share your Telegram payment receipt."
        )
        return

    delivered = await deliver_pending_invite(user, context.bot, message)
    if not delivered:
        await message.reply_text(
            "Your payment is safely recorded and your membership is active. "
            "The invite link could not be delivered right now. Send /start later to retry, "
            "or contact the owner if the problem continues."
        )

    try:
        await context.bot.send_message(
            owner_id(),
            f"New Stars payment: {user.full_name} (ID {user.id}) paid {STAR_PRICE} Stars for 30 days."
        )
    except Exception:
        pass


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("No action is in progress. Use /start to open the membership menu.")


def main():
    validate_config()
    initialize_database()
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CallbackQueryHandler(menu_callback))
    app.add_handler(PreCheckoutQueryHandler(precheckout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))

    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("subscribers", subscribers_command))
    app.add_handler(CommandHandler("pending", pending_command))
    app.add_handler(CommandHandler("approve", approve_command))
    app.add_handler(CommandHandler("reject", reject_command))

    setup_scheduler(app)
    logger.info("Subscription bot is starting.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
