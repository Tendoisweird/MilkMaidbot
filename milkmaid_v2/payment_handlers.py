
import logging

from telegram import LabeledPrice, Update
from telegram.ext import ContextTypes

from config import settings
from payment_service import process_star_payment
from subscription_service import get_active_subscription
from channel_service import create_member_invite

from content_service import (
    get_content_item,
    member_owns_content,
    record_content_purchase,
)

from design import brand_message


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
        description=(
            f"MILK MAID | Premium membership for "
            f"{package_days} days."
        ),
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


async def send_content_invoice(
    chat_id: int,
    telegram_id: int,
    context: ContextTypes.DEFAULT_TYPE,
    item_id: int,
):
    item = await get_content_item(item_id)

    if item is None:
        raise ValueError("This content is unavailable.")

    if await member_owns_content(telegram_id, item_id):
        await context.bot.send_message(
            chat_id=chat_id,
            text=brand_message(
                "ALREADY PURCHASED",
                "You already own this content. "
                "Your permanent access is being restored.",
            ),
        )
        await send_purchased_content(
            chat_id, context, item
        )
        return

    await context.bot.send_invoice(
        chat_id=chat_id,
        title=item.title[:32],
        description=(
            f"MILK MAID | {item.description or item.title}"
        )[:255],
        payload=f"content:{item.id}",
        provider_token="",
        currency="XTR",
        prices=[
            LabeledPrice(
                label=item.title[:32],
                amount=item.price_stars,
            )
        ],
    )


async def send_purchased_content(
    chat_id: int,
    context: ContextTypes.DEFAULT_TYPE,
    item,
):
    caption = brand_message(
        "YOUR PURCHASED CONTENT",
        item.title,
    )

    if item.description:
        caption += "\n\n" + item.description

    caption += "\n\nPERMANENT ACCESS — THIS CONTENT IS YOURS."

    if item.content_type == "video":
        await context.bot.send_video(
            chat_id=chat_id,
            video=item.content_file_id,
            caption=caption,
        )
    elif item.content_type == "photo":
        await context.bot.send_photo(
            chat_id=chat_id,
            photo=item.content_file_id,
            caption=caption,
        )
    else:
        raise ValueError("Unsupported content type.")


async def precheckout_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.pre_checkout_query
    payload = query.invoice_payload

    try:
        if query.currency != "XTR":
            raise ValueError("Invalid currency.")

        parts = payload.split(":")

        if len(parts) != 2:
            raise ValueError("Invalid payment payload.")

        if parts[0] == "subscription":
            package_days = int(parts[1])

            expected_amount = {
                7: settings.SUBSCRIPTION_7_DAY_STARS,
                30: settings.SUBSCRIPTION_30_DAY_STARS,
            }.get(package_days)

            if (
                expected_amount is None
                or query.total_amount != expected_amount
            ):
                raise ValueError("Incorrect subscription amount.")

        elif parts[0] == "content":
            item_id = int(parts[1])
            item = await get_content_item(item_id)

            if (
                item is None
                or query.total_amount != item.price_stars
            ):
                raise ValueError("Content payment is invalid.")

            if await member_owns_content(
                query.from_user.id, item_id
            ):
                raise ValueError("You already own this content.")

        else:
            raise ValueError("Unknown payment type.")

        await query.answer(ok=True)

    except (ValueError, IndexError):
        await query.answer(
            ok=False,
            error_message=(
                "This payment option is invalid or unavailable."
            ),
        )


async def successful_payment_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    message = update.effective_message
    payment = message.successful_payment
    payload = payment.invoice_payload

    try:
        parts = payload.split(":")

        if len(parts) != 2:
            raise ValueError("Invalid payment payload.")

        if parts[0] == "content":
            item_id = int(parts[1])

            processed = await record_content_purchase(
                telegram_id=message.from_user.id,
                item_id=item_id,
                successful_payment=payment,
            )

            if not processed:
                await message.reply_text(
                    brand_message(
                        "PURCHASE ALREADY RECORDED",
                        "If you own this item, use the content "
                        "menu to access it again.",
                    )
                )
                return

            item = await get_content_item(item_id)

            if item is None:
                raise ValueError("Purchased content is unavailable.")

            await message.reply_text(
                brand_message(
                    "PAYMENT SUCCESSFUL",
                    "This content is now yours permanently.",
                )
            )

            await send_purchased_content(
                message.chat_id, context, item
            )
            return

        if parts[0] != "subscription":
            raise ValueError("Unknown payment type.")

        package_days = int(parts[1])

        if package_days not in (7, 30):
            raise ValueError("Invalid subscription package.")

        processed = await process_star_payment(
            telegram_id=message.from_user.id,
            package_days=package_days,
            successful_payment=payment,
        )

        if not processed:
            await message.reply_text(
                brand_message(
                    "PAYMENT ALREADY PROCESSED",
                    "This payment has already been processed.",
                )
            )
            return

    except Exception:
        logger.exception("Could not process successful Telegram payment")

        await message.reply_text(
            brand_message(
                "PAYMENT SUPPORT",
                "Your payment was received, but activation needs "
                "assistance. Please contact the administrator with "
                "your Telegram payment receipt. Do not pay again.",
            )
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
            brand_message(
                "SUBSCRIPTION ACTIVE",
                f"Package: {package_days} days\n\n"
                "Your private channel invitation:\n"
                f"{invite_link}\n\n"
                "This invitation is single-use and expires "
                "with your subscription.",
            )
        )

    except Exception:
        logger.exception("Payment succeeded but channel invitation failed")

        await message.reply_text(
            brand_message(
                "SUBSCRIPTION ACTIVE",
                "Your payment was successful, but we could not "
                "create your channel invitation. Please contact "
                "the administrator. Do not pay again.",
            )
        )
