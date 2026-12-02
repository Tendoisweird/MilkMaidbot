
import logging

from telegram import LabeledPrice, Update
from telegram.ext import ContextTypes

from config import settings
from payment_service import process_star_payment
from subscription_service import get_active_subscription
from channel_service import create_member_invite


logger = logging.getLogger(__name__)


async def send_subscription_invoice(
    chat_id: int,
    context: ContextTypes.DEFAULT_TYPE,
    package_days: int,
):
    prices = {
        7: settings.SUBSCRIPTION_7_DAY_STARS,
        30: settings.SUBSCRIPTION_30_DAY_STARS,
    }

    if package_days not in prices:
        raise ValueError("Invalid subscription package")

    amount = prices[package_days]

    await context.bot.send_invoice(
        chat_id=chat_id,
        title=f"{package_days}-Day Premium Subscription",
        description=f"Access to Milk Maid for {package_days} days.",
        payload=f"subscription:{package_days}",
        provider_token="",
        currency="XTR",
        prices=[
            LabeledPrice(
                label=f"{package_days}-Day Subscription",
                amount=amount,
            )
        ],
    )


async def precheckout_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.pre_checkout_query

    try:
        package_days = int(query.invoice_payload.split(":")[1])

        expected_amount = {
            7: settings.SUBSCRIPTION_7_DAY_STARS,
            30: settings.SUBSCRIPTION_30_DAY_STARS,
        }.get(package_days)

        valid = (
            query.invoice_payload == f"subscription:{package_days}"
            and expected_amount == query.total_amount
            and query.currency == "XTR"
        )

        if not valid:
            raise ValueError("Payment details do not match.")

        await query.answer(ok=True)

    except (ValueError, IndexError):
        await query.answer(
            ok=False,
            error_message="This payment option is invalid. Please try again.",
        )


async def successful_payment_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    message = update.effective_message
    payment = message.successful_payment

    try:
        package_days = int(payment.invoice_payload.split(":")[1])

        if payment.invoice_payload != f"subscription:{package_days}":
            raise ValueError("Invalid payment payload")

        processed = await process_star_payment(
            telegram_id=message.from_user.id,
            package_days=package_days,
            successful_payment=payment,
        )

        if not processed:
            await message.reply_text(
                "This payment has already been processed."
            )
            return

    except Exception:
        logger.exception("Could not process successful Telegram payment")

        await message.reply_text(
            "Your payment was received, but activation needs assistance. "
            "Please contact the administrator with your Telegram payment "
            "receipt. Do not pay again."
        )
        return

    try:
        subscription = await get_active_subscription(
            message.from_user.id
        )

        if subscription is None:
            raise ValueError("Active subscription was not found.")

        invite_link = await create_member_invite(
            context.bot,
            subscription.expires_at,
        )

        await message.reply_text(
            "❤️ Payment successful! Your subscription is active.\n\n"
            f"Package: {package_days} days\n\n"
            "Your private channel invitation:\n"
            f"{invite_link}\n\n"
            "This invitation is single-use and expires with your subscription."
        )

    except Exception:
        logger.exception("Payment succeeded but channel invitation failed")

        await message.reply_text(
            "Your payment was successful and your subscription is active, "
            "but we could not create your channel invitation. "
            "Please contact the administrator. Do not pay again."
        )
