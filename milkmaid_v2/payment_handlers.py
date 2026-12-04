
import logging
from datetime import timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from telegram import (
    LabeledPrice,
    InputPaidMediaPhoto,
    InputPaidMediaVideo,
)

from config import settings
from database import SessionLocal
from models import GiftSubscription, Member, Tip
from design import brand_message
from content_service import (
    get_content_item,
    member_owns_content,
    record_content_purchase,
    record_paid_media_purchase,
)
from payment_service import process_star_payment
from gift_service import process_gift_payment
from tip_service import process_tip_payment
from channel_service import create_member_invite


logger = logging.getLogger(__name__)
LOCAL_TIMEZONE = ZoneInfo("Africa/Johannesburg")


def format_local_date(value):
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)

    return value.astimezone(LOCAL_TIMEZONE).strftime(
        "%d %B %Y at %H:%M"
    )


async def send_subscription_invoice(chat_id, context, package_days):
    prices = {
        7: settings.SUBSCRIPTION_7_DAY_STARS,
        30: settings.SUBSCRIPTION_30_DAY_STARS,
    }

    if package_days not in prices:
        return

    amount = prices[package_days]

    await context.bot.send_invoice(
        chat_id=chat_id,
        title=f"MILK MAID — {package_days} Day Subscription",
        description=f"{package_days} days of MILK MAID membership.",
        payload=f"subscription:{package_days}",
        provider_token="",
        currency="XTR",
        prices=[
            LabeledPrice(
                label=f"{package_days} Day Subscription",
                amount=amount,
            )
        ],
    )


async def send_content_invoice(chat_id, telegram_id, context, item_id):
    """Legacy invoice sender retained for compatibility."""

    item = await get_content_item(item_id)

    if item is None or not item.is_active:
        await context.bot.send_message(
            chat_id=chat_id,
            text=brand_message(
                "UNAVAILABLE",
                "This premium content is no longer available.",
            ),
        )
        return

    if await member_owns_content(telegram_id, item_id):
        await send_purchased_content(
            chat_id=chat_id,
            context=context,
            item=item,
        )
        return

    await context.bot.send_invoice(
        chat_id=chat_id,
        title=item.title[:32],
        description=(
            item.description[:255]
            if item.description
            else "Unlock this premium content permanently."
        ),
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


async def send_paid_content(chat_id, telegram_id, context, item_id):
    """Send native Stars checkout only when the member does not own the item."""

    item = await get_content_item(item_id)

    if (
        item is None
        or not item.is_active
        or item.content_type not in ("photo", "video")
    ):
        await context.bot.send_message(
            chat_id=chat_id,
            text=brand_message(
                "UNAVAILABLE",
                "This premium content is no longer available.",
            ),
        )
        return

    # Prevent repeat checkout for content already purchased.
    if await member_owns_content(telegram_id, item_id):
        await send_purchased_content(
            chat_id=chat_id,
            context=context,
            item=item,
        )
        return

    payload = f"content:{item.id}:{telegram_id}"

    if item.content_type == "photo":
        paid_media = InputPaidMediaPhoto(
            media=item.content_file_id,
        )
    else:
        paid_media = InputPaidMediaVideo(
            media=item.content_file_id,
        )

    caption = brand_message(
        "PREMIUM CONTENT",
        f"{item.title}\n\n"
        f"{item.description or 'Unlock this premium content.'}\n\n"
        "Pay once to unlock permanently.",
    )

    await context.bot.send_paid_media(
        chat_id=chat_id,
        star_count=item.price_stars,
        media=[paid_media],
        payload=payload,
        caption=caption,
    )


async def paid_media_purchased_handler(update, context):
    """Record Telegram-confirmed purchases of native paid media."""

    purchased = update.purchased_paid_media

    if purchased is None:
        return

    telegram_id = purchased.from_user.id
    payload = purchased.paid_media_payload

    parts = payload.split(":")

    if len(parts) != 3 or parts[0] != "content":
        logger.warning("Invalid paid-media payload received.")
        return

    try:
        item_id = int(parts[1])
        payload_telegram_id = int(parts[2])
    except ValueError:
        logger.warning("Invalid IDs in paid-media payload.")
        return

    if payload_telegram_id != telegram_id:
        logger.warning(
            "Paid-media purchaser does not match payload owner."
        )
        return

    try:
        recorded = await record_paid_media_purchase(
            telegram_id=telegram_id,
            item_id=item_id,
            payload=payload,
        )

        if not recorded:
            logger.info(
                "Paid-media purchase already recorded for user %s, item %s.",
                telegram_id,
                item_id,
            )
            return

        await context.bot.send_message(
            chat_id=telegram_id,
            text=brand_message(
                "PURCHASE COMPLETE",
                "Your premium content has been unlocked successfully.\n\n"
                "It is now saved in MY PURCHASED CONTENT "
                "and belongs to you permanently.",
            ),
        )

    except ValueError:
        logger.exception("Paid-media purchase validation failed.")
    except Exception:
        logger.exception("Could not record paid-media purchase.")
        try:
            await context.bot.send_message(
                chat_id=telegram_id,
                text=brand_message(
                    "PURCHASE RECEIVED",
                    "Telegram confirmed your purchase, but we couldn't "
                    "update your library record. Please contact support. "
                    "Do not purchase the same content again.",
                ),
            )
        except Exception:
            logger.exception("Could not notify paid-media purchaser.")


async def get_gift_checkout_amount(gift_id, telegram_id):
    async with SessionLocal() as session:
        result = await session.execute(
            select(GiftSubscription.amount)
            .join(
                Member,
                GiftSubscription.sender_member_id == Member.id,
            )
            .where(
                GiftSubscription.id == gift_id,
                GiftSubscription.status == "pending",
                GiftSubscription.currency == "XTR",
                Member.telegram_id == telegram_id,
            )
        )
        return result.scalar_one_or_none()


async def get_tip_checkout_amount(tip_id, telegram_id):
    """Return the amount only if this user owns a pending tip."""

    async with SessionLocal() as session:
        result = await session.execute(
            select(Tip.amount)
            .join(Member, Tip.member_id == Member.id)
            .where(
                Tip.id == tip_id,
                Tip.status == "pending",
                Tip.currency == "XTR",
                Member.telegram_id == telegram_id,
            )
        )
        return result.scalar_one_or_none()


async def precheckout_handler(update, context):
    query = update.pre_checkout_query
    payload = query.invoice_payload.split(":")

    if query.currency != "XTR":
        await query.answer(
            ok=False,
            error_message="Invalid payment currency.",
        )
        return

    if len(payload) != 2:
        await query.answer(
            ok=False,
            error_message="Invalid payment details.",
        )
        return

    payment_type, reference = payload

    try:
        reference_id = int(reference)
    except ValueError:
        await query.answer(
            ok=False,
            error_message="Invalid payment details.",
        )
        return

    expected_amount = None

    if payment_type == "subscription":
        prices = {
            7: settings.SUBSCRIPTION_7_DAY_STARS,
            30: settings.SUBSCRIPTION_30_DAY_STARS,
        }
        expected_amount = prices.get(reference_id)

    elif payment_type == "content":
        item = await get_content_item(reference_id)
        if item is not None and item.is_active:
            expected_amount = item.price_stars

    elif payment_type == "gift":
        try:
            expected_amount = await get_gift_checkout_amount(
                reference_id,
                query.from_user.id,
            )
        except Exception:
            expected_amount = None

        if expected_amount is None:
            await query.answer(
                ok=False,
                error_message=(
                    "This gift is unavailable or does not belong to you."
                ),
            )
            return

    elif payment_type == "tip":
        try:
            expected_amount = await get_tip_checkout_amount(
                reference_id,
                query.from_user.id,
            )
        except Exception:
            expected_amount = None

        if expected_amount is None:
            await query.answer(
                ok=False,
                error_message=(
                    "This tip is unavailable or does not belong to you."
                ),
            )
            return

    if expected_amount is None:
        await query.answer(
            ok=False,
            error_message="This payment option is unavailable.",
        )
        return

    if query.total_amount != expected_amount:
        await query.answer(
            ok=False,
            error_message="Incorrect payment amount.",
        )
        return

    await query.answer(ok=True)


async def send_purchased_content(chat_id, context, item):
    caption = brand_message(
        "PURCHASE COMPLETE",
        f"{item.title}\n\n"
        "This content now belongs to you permanently.",
    )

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
        await context.bot.send_message(
            chat_id=chat_id,
            text=brand_message(
                "CONTENT ERROR",
                "This content format is not supported.",
            ),
        )


async def handle_gift_payment(update, context, gift_id):
    message = update.effective_message
    payment = message.successful_payment

    try:
        result = await process_gift_payment(
            gift_id=gift_id,
            sender_telegram_id=update.effective_user.id,
            successful_payment=payment,
        )
    except ValueError:
        result = False
    except Exception:
        result = False

    if not result:
        await message.reply_text(
            brand_message(
                "GIFT PAYMENT NOTICE",
                "We couldn't process this gift payment or it was "
                "already recorded. If Stars were deducted, "
                "please contact support.",
            )
        )
        return

    starts_at = result["starts_at"]
    expires_at = result["expires_at"]
    recipient_id = result["recipient_telegram_id"]
    package_days = result["package_days"]

    if result["queued"]:
        recipient_text = brand_message(
            "YOU RECEIVED A GIFT",
            f"Someone has gifted you a {package_days}-day "
            "MILK MAID subscription!\n\n"
            "Your current subscription is still active.\n\n"
            "Your gifted subscription will start automatically on:\n"
            f"{format_local_date(starts_at)}\n\n"
            "It will expire on:\n"
            f"{format_local_date(expires_at)}",
        )
    else:
        recipient_text = brand_message(
            "YOU RECEIVED A GIFT",
            f"Someone has gifted you a {package_days}-day "
            "MILK MAID subscription!\n\n"
            "Your gift is now active.\n\n"
            f"Start: {format_local_date(starts_at)}\n"
            f"Expiry: {format_local_date(expires_at)}",
        )

    try:
        await context.bot.send_message(
            chat_id=recipient_id,
            text=recipient_text,
        )

        if not result["queued"]:
            invite_link = await create_member_invite(
                context.bot,
                expires_at,
            )

            await context.bot.send_message(
                chat_id=recipient_id,
                text=brand_message(
                    "YOUR PRIVATE INVITATION",
                    "Use this link to enter MILK MAID:\n\n"
                    f"{invite_link}",
                ),
            )
    except Exception:
        pass

    await message.reply_text(
        brand_message(
            "GIFT PAYMENT SUCCESSFUL",
            f"Your {package_days}-day gift has been paid for.\n\n"
            f"Recipient: {result['recipient_name']}\n"
            f"Amount: {result['amount']} Stars\n\n"
            + (
                "The recipient's current subscription is still running. "
                "The gift will begin automatically on:\n"
                f"{format_local_date(starts_at)}"
                if result["queued"]
                else "The recipient's gift is now active."
            ),
        )
    )


async def handle_tip_payment(update, context, tip_id):
    message = update.effective_message
    payment = message.successful_payment

    try:
        result = await process_tip_payment(
            tip_id=tip_id,
            telegram_id=update.effective_user.id,
            successful_payment=payment,
        )
    except ValueError:
        result = False
    except Exception:
        result = False

    if not result:
        await message.reply_text(
            brand_message(
                "TIP PAYMENT NOTICE",
                "We couldn't record this tip or it was already processed. "
                "If Stars were deducted, please contact support.",
            )
        )
        return

    await message.reply_text(
        brand_message(
            "THANK YOU FOR YOUR SUPPORT",
            f"Your {result['amount']} Stars tip has been received.\n\n"
            "Your support helps keep MILK MAID running.\n\n"
            "Thank you for supporting us.",
        )
    )


async def successful_payment_handler(update, context):
    message = update.effective_message
    payment = message.successful_payment
    payload = payment.invoice_payload.split(":")

    if len(payload) != 2:
        await message.reply_text(
            brand_message(
                "PAYMENT ERROR",
                "We couldn't identify this payment. Please contact support.",
            )
        )
        return

    payment_type, reference = payload

    try:
        reference_id = int(reference)
    except ValueError:
        await message.reply_text(
            brand_message(
                "PAYMENT ERROR",
                "The payment details are invalid.",
            )
        )
        return

    if payment_type == "gift":
        await handle_gift_payment(update, context, reference_id)
        return

    if payment_type == "tip":
        await handle_tip_payment(update, context, reference_id)
        return

    if payment_type == "subscription":
        try:
            result = await process_star_payment(
                telegram_id=update.effective_user.id,
                package_days=reference_id,
                successful_payment=payment,
            )
        except ValueError:
            result = False

        if not result:
            await message.reply_text(
                brand_message(
                    "PAYMENT NOTICE",
                    "This payment could not be processed or was already recorded. "
                    "Please contact support if Stars were deducted.",
                )
            )
            return

        starts_at = result["starts_at"]
        expires_at = result["expires_at"]

        if result["queued"]:
            await message.reply_text(
                brand_message(
                    "PAYMENT SUCCESSFUL",
                    f"Your {reference_id}-day subscription has been paid for.\n\n"
                    "Your current subscription is still running. "
                    "Your new subscription will begin automatically on:\n"
                    f"{format_local_date(starts_at)}\n\n"
                    "Your new expiry date will be:\n"
                    f"{format_local_date(expires_at)}\n\n"
                    "You do not need to buy another subscription.",
                )
            )
            return

        try:
            invite_link = await create_member_invite(
                context.bot,
                expires_at,
            )

            await message.reply_text(
                brand_message(
                    "PAYMENT SUCCESSFUL",
                    f"Your {reference_id}-day subscription is now active.\n\n"
                    f"Start date: {format_local_date(starts_at)}\n"
                    f"Expiry date: {format_local_date(expires_at)}\n\n"
                    "Use your private invitation link below to enter MILK MAID.",
                )
            )

            await message.reply_text(invite_link)

        except Exception:
            await message.reply_text(
                brand_message(
                    "PAYMENT SUCCESSFUL",
                    "Your subscription payment was recorded and activated, "
                    "but we couldn't create your invitation link. "
                    "Please contact support.",
                )
            )
        return

    if payment_type == "content":
        try:
            processed = await record_content_purchase(
                telegram_id=update.effective_user.id,
                item_id=reference_id,
                successful_payment=payment,
            )
        except ValueError:
            processed = False

        if not processed:
            await message.reply_text(
                brand_message(
                    "PAYMENT NOTICE",
                    "This purchase could not be processed or was already recorded. "
                    "Please contact support if Stars were deducted.",
                )
            )
            return

        item = await get_content_item(reference_id)

        if item is None:
            await message.reply_text(
                brand_message(
                    "PURCHASE RECORDED",
                    "Your payment was recorded, but this content is unavailable. "
                    "Please contact support.",
                )
            )
            return

        await send_purchased_content(
            chat_id=message.chat_id,
            context=context,
            item=item,
        )
        return

    await message.reply_text(
        brand_message(
            "PAYMENT ERROR",
            "We don't recognise this payment type. Please contact support.",
        )
    )
