
from telegram import Update
from telegram.ext import (
    ContextTypes,
    ConversationHandler,
    CommandHandler,
    MessageHandler,
    filters,
)

from config import settings
from content_service import create_content_item
from design import brand_message


TITLE, DESCRIPTION, FULL_MEDIA, PRICE, PREVIEW_CHOICE, PREVIEW_MEDIA = range(6)


def is_admin(user_id):
    return user_id == settings.OWNER_ID


async def add_content_start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    if not is_admin(update.effective_user.id):
        await update.effective_message.reply_text(
            brand_message("ACCESS DENIED", "Administrator access only.")
        )
        return ConversationHandler.END

    context.user_data["new_content"] = {}

    await update.effective_message.reply_text(
        brand_message(
            "ADD PREMIUM CONTENT",
            "STEP 1 OF 6\n\n"
            "Send the content title.\n\n"
            "Use /cancel at any time to stop.",
        )
    )
    return TITLE


async def receive_title(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    title = update.effective_message.text.strip()

    if not title or len(title) > 160:
        await update.effective_message.reply_text(
            brand_message(
                "INVALID TITLE",
                "Send a title between 1 and 160 characters.",
            )
        )
        return TITLE

    context.user_data["new_content"]["title"] = title

    await update.effective_message.reply_text(
        brand_message(
            "CONTENT DESCRIPTION",
            "STEP 2 OF 6\n\n"
            "Send the description.\n\n"
            "Use /skip if you don't want a description.",
        )
    )
    return DESCRIPTION


async def receive_description(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    context.user_data["new_content"]["description"] = (
        update.effective_message.text.strip()
    )

    await update.effective_message.reply_text(
        brand_message(
            "PRIVATE FULL MEDIA",
            "STEP 3 OF 6\n\n"
            "Upload the FULL private photo or video.\n\n"
            "This is the media customers receive after purchasing.",
        )
    )
    return FULL_MEDIA


async def skip_description(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    context.user_data["new_content"]["description"] = ""

    await update.effective_message.reply_text(
        brand_message(
            "PRIVATE FULL MEDIA",
            "STEP 3 OF 6\n\n"
            "Upload the FULL private photo or video.\n\n"
            "This is the media customers receive after purchasing.",
        )
    )
    return FULL_MEDIA


async def receive_full_media(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    message = update.effective_message

    if message.video:
        file_id = message.video.file_id
        media_type = "video"
    elif message.photo:
        file_id = message.photo[-1].file_id
        media_type = "photo"
    else:
        await message.reply_text(
            brand_message(
                "INVALID MEDIA",
                "Please upload a photo or video.",
            )
        )
        return FULL_MEDIA

    context.user_data["new_content"]["content_file_id"] = file_id
    context.user_data["new_content"]["content_type"] = media_type

    await message.reply_text(
        brand_message(
            "SET CONTENT PRICE",
            "STEP 4 OF 6\n\n"
            "Enter the price in Telegram Stars.\n\n"
            "Example: 100",
        )
    )
    return PRICE


async def receive_price(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    try:
        price = int(update.effective_message.text.strip())

        if price < 1:
            raise ValueError

    except (ValueError, TypeError):
        await update.effective_message.reply_text(
            brand_message(
                "INVALID PRICE",
                "Enter a whole number of at least 1 Star.",
            )
        )
        return PRICE

    context.user_data["new_content"]["price_stars"] = price

    await update.effective_message.reply_text(
        brand_message(
            "PUBLIC PREVIEW",
            "STEP 5 OF 6\n\n"
            "Would you like to add a PUBLIC PREVIEW?\n\n"
            "Reply YES or NO.\n\n"
            "The full paid media remains private.",
        )
    )
    return PREVIEW_CHOICE


async def save_content(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    data = context.user_data.get("new_content", {})

    try:
        item = await create_content_item(
            title=data["title"],
            description=data.get("description", ""),
            content_file_id=data["content_file_id"],
            content_type=data["content_type"],
            price_stars=data["price_stars"],
            preview_file_id=data.get("preview_file_id"),
            preview_type=data.get("preview_type"),
            is_public_preview=bool(data.get("preview_file_id")),
        )

        await update.effective_message.reply_text(
            brand_message(
                "CONTENT ADDED SUCCESSFULLY",
                f"CONTENT ID: {item.id}\n\n"
                f"TITLE: {item.title}\n"
                f"PRICE: {item.price_stars} Stars\n"
                f"PUBLIC PREVIEW: "
                f"{'YES' if item.is_public_preview else 'NO'}\n\n"
                "The full media is stored separately "
                "for paid access.",
            )
        )

    except Exception:
        await update.effective_message.reply_text(
            brand_message(
                "UPLOAD ERROR",
                "The content could not be saved. "
                "Please try again or contact support.",
            )
        )
        raise

    finally:
        context.user_data.pop("new_content", None)

    return ConversationHandler.END


async def receive_preview_choice(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    choice = update.effective_message.text.strip().lower()

    if choice in ("no", "n"):
        return await save_content(update, context)

    if choice in ("yes", "y"):
        await update.effective_message.reply_text(
            brand_message(
                "UPLOAD PUBLIC PREVIEW",
                "STEP 6 OF 6\n\n"
                "Upload a SEPARATE public preview photo or video.\n\n"
                "Do not upload the full private media here.",
            )
        )
        return PREVIEW_MEDIA

    await update.effective_message.reply_text(
        brand_message(
            "PLEASE CHOOSE",
            "Reply YES or NO.",
        )
    )
    return PREVIEW_CHOICE


async def receive_preview_media(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    message = update.effective_message

    if message.video:
        file_id = message.video.file_id
        media_type = "video"
    elif message.photo:
        file_id = message.photo[-1].file_id
        media_type = "photo"
    else:
        await message.reply_text(
            brand_message(
                "INVALID PREVIEW",
                "Upload a separate preview photo or video.",
            )
        )
        return PREVIEW_MEDIA

    context.user_data["new_content"]["preview_file_id"] = file_id
    context.user_data["new_content"]["preview_type"] = media_type

    return await save_content(update, context)


async def cancel_content_upload(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    context.user_data.pop("new_content", None)

    await update.effective_message.reply_text(
        brand_message(
            "UPLOAD CANCELLED",
            "The content upload was cancelled.",
        )
    )
    return ConversationHandler.END


def content_upload_conversation():
    return ConversationHandler(
        entry_points=[
            CommandHandler("addcontent", add_content_start),
        ],
        states={
            TITLE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_title,
                ),
            ],
            DESCRIPTION: [
                CommandHandler("skip", skip_description),
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_description,
                ),
            ],
            FULL_MEDIA: [
                MessageHandler(
                    filters.PHOTO | filters.VIDEO,
                    receive_full_media,
                ),
            ],
            PRICE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_price,
                ),
            ],
            PREVIEW_CHOICE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    receive_preview_choice,
                ),
            ],
            PREVIEW_MEDIA: [
                MessageHandler(
                    filters.PHOTO | filters.VIDEO,
                    receive_preview_media,
                ),
            ],
        },
        fallbacks=[
            CommandHandler("cancel", cancel_content_upload),
        ],
        allow_reentry=True,
        per_chat=True,
        per_user=True,
    )
