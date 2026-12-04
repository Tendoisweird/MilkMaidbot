from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes
from sqlalchemy import select

from design import brand_message, back_content_keyboard
from database import SessionLocal
from models import Member, ContentPurchase, ContentItem

from content_service import (
    list_active_content,
    list_public_previews,
    get_content_item,
    member_owns_content,
)

from payment_handlers import (
    send_paid_content,
    send_purchased_content,
)

from preview_reactions import (
    get_reaction_summary,
    preview_reaction_keyboard,
)


def content_home_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "PUBLIC PREVIEWS",
                callback_data="content:previews",
            ),
        ],
        [
            InlineKeyboardButton(
                "LOCKED PREMIUM CONTENT",
                callback_data="content:locked",
            ),
        ],
        [
            InlineKeyboardButton(
                "MY PURCHASED CONTENT",
                callback_data="content:owned",
            ),
        ],
        [
            InlineKeyboardButton(
                "⌂ BACK TO HOME",
                callback_data="home:back",
            ),
        ],
    ])


def content_item_keyboard(item_id: int, button_text="VIEW CONTENT"):
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                button_text,
                callback_data=f"content:item:{item_id}",
            )
        ],
        [
            InlineKeyboardButton(
                "‹ BACK TO CONTENT",
                callback_data="content:back",
            )
        ],
        [
            InlineKeyboardButton(
                "⌂ HOME",
                callback_data="home:back",
            )
        ],
    ])


async def show_content_library(message):
    await message.reply_text(
        brand_message(
            "CONTENT LIBRARY",
            "Explore public previews, unlock premium content, "
            "or revisit content you have already purchased.",
        ),
        reply_markup=content_home_keyboard(),
    )


async def content_home_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    await show_content_library(update.effective_message)


async def show_public_previews(query):
    items = await list_public_previews()

    await query.message.reply_text(
        brand_message(
            "PUBLIC PREVIEWS",
            "Explore content before purchasing.",
        ),
    )

    if not items:
        await query.message.reply_text(
            brand_message(
                "NO PREVIEWS",
                "There are no public previews available yet.",
            ),
            reply_markup=back_content_keyboard(),
        )
        return

    for item in items:
        caption = brand_message("PUBLIC PREVIEW", item.title)

        if item.description:
            caption += "\n\n" + item.description

        counts, selected = await get_reaction_summary(
            item.id,
            query.from_user.id,
        )

        reaction_keyboard = preview_reaction_keyboard(
            item.id,
            counts,
            selected,
        )

        if item.preview_file_id and item.preview_type == "video":
            await query.message.reply_video(
                video=item.preview_file_id,
                caption=caption,
                reply_markup=reaction_keyboard,
            )

        elif item.preview_file_id and item.preview_type == "photo":
            await query.message.reply_photo(
                photo=item.preview_file_id,
                caption=caption,
                reply_markup=reaction_keyboard,
            )

        await query.message.reply_text(
            brand_message(
                item.title,
                f"Full content: {item.price_stars} Stars",
            ),
            reply_markup=content_item_keyboard(
                item.id,
                "VIEW FULL CONTENT",
            ),
        )


async def show_locked_content(query, context):
    """Immediately send each item's native paid-media checkout."""

    items = await list_active_content()

    if not items:
        await query.message.reply_text(
            brand_message(
                "LOCKED PREMIUM CONTENT",
                "No premium content is available yet.",
            ),
            reply_markup=back_content_keyboard(),
        )
        return

    sent_any = False

    for item in items:
        if item.content_type not in ("photo", "video"):
            continue

        sent_any = True

        if await member_owns_content(query.from_user.id, item.id):
            await send_purchased_content(
                chat_id=query.message.chat_id,
                context=context,
                item=item,
            )
        else:
            await send_paid_content(
                chat_id=query.message.chat_id,
                telegram_id=query.from_user.id,
                context=context,
                item_id=item.id,
            )

    if not sent_any:
        await query.message.reply_text(
            brand_message(
                "LOCKED PREMIUM CONTENT",
                "There are no available premium photos or videos yet.",
            ),
            reply_markup=back_content_keyboard(),
        )


async def show_content_details(query, item_id: int):
    item = await get_content_item(item_id)

    if item is None or not item.is_active:
        await query.message.reply_text(
            brand_message(
                "UNAVAILABLE",
                "This content is currently unavailable.",
            ),
            reply_markup=back_content_keyboard(),
        )
        return

    if await member_owns_content(query.from_user.id, item_id):
        await query.message.reply_text(
            brand_message(
                item.title,
                "YOU OWN THIS CONTENT PERMANENTLY.",
            ),
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "OPEN MY CONTENT",
                        callback_data=f"content:get:{item.id}",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "‹ BACK TO CONTENT",
                        callback_data="content:back",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "⌂ HOME",
                        callback_data="home:back",
                    )
                ],
            ]),
        )
        return

    await query.message.reply_text(
        brand_message(
            item.title,
            f"{item.description or 'Premium content'}\n\n"
            f"UNLOCK PRICE: {item.price_stars} STARS",
        ),
        reply_markup=InlineKeyboardMarkup([
            [
                InlineKeyboardButton(
                    f"BUY FOR {item.price_stars} STARS",
                    callback_data=f"content:buy:{item.id}",
                )
            ],
            [
                InlineKeyboardButton(
                    "‹ BACK TO CONTENT",
                    callback_data="content:back",
                )
            ],
            [
                InlineKeyboardButton(
                    "⌂ HOME",
                    callback_data="home:back",
                )
            ],
        ]),
    )


async def show_owned_content(query):
    async with SessionLocal() as session:
        result = await session.execute(
            select(ContentItem)
            .join(
                ContentPurchase,
                ContentPurchase.content_item_id == ContentItem.id,
            )
            .join(
                Member,
                ContentPurchase.member_id == Member.id,
            )
            .where(
                Member.telegram_id == query.from_user.id
            )
            .order_by(ContentPurchase.purchased_at.desc())
        )

        items = list(result.scalars().all())

    if not items:
        await query.message.reply_text(
            brand_message(
                "MY PURCHASED CONTENT",
                "You haven't purchased any premium content yet.",
            ),
            reply_markup=back_content_keyboard(),
        )
        return

    await query.message.reply_text(
        brand_message(
            "MY PURCHASED CONTENT",
            "Everything listed here belongs to you permanently.",
        )
    )

    for item in items:
        await query.message.reply_text(
            brand_message("OWNED CONTENT", item.title),
            reply_markup=InlineKeyboardMarkup([
                [
                    InlineKeyboardButton(
                        "OPEN CONTENT",
                        callback_data=f"content:get:{item.id}",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "‹ BACK TO CONTENT",
                        callback_data="content:back",
                    )
                ],
                [
                    InlineKeyboardButton(
                        "⌂ HOME",
                        callback_data="home:back",
                    )
                ],
            ]),
        )


async def send_owned_content(
    query,
    item_id: int,
    context: ContextTypes.DEFAULT_TYPE,
):
    async with SessionLocal() as session:
        result = await session.execute(
            select(ContentItem)
            .join(
                ContentPurchase,
                ContentPurchase.content_item_id == ContentItem.id,
            )
            .join(
                Member,
                ContentPurchase.member_id == Member.id,
            )
            .where(
                Member.telegram_id == query.from_user.id,
                ContentItem.id == item_id,
            )
        )

        item = result.scalar_one_or_none()

    if item is None:
        await query.message.reply_text(
            brand_message(
                "ACCESS DENIED",
                "You haven't purchased this content.",
            ),
            reply_markup=back_content_keyboard(),
        )
        return

    await send_purchased_content(
        query.message.chat_id,
        context,
        item,
    )


async def content_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query
    await query.answer()

    data = query.data

    if data == "content:previews":
        await show_public_previews(query)

    elif data == "content:locked":
        await show_locked_content(query, context)

    elif data == "content:owned":
        await show_owned_content(query)

    elif data == "content:back":
        await show_content_library(query.message)

    elif data.startswith("content:item:"):
        try:
            item_id = int(data.split(":")[2])
        except (ValueError, IndexError):
            return

        await show_content_details(query, item_id)

    elif data.startswith("content:buy:"):
        try:
            item_id = int(data.split(":")[2])
        except (ValueError, IndexError):
            return

        await send_paid_content(
            chat_id=query.message.chat_id,
            telegram_id=query.from_user.id,
            context=context,
            item_id=item_id,
        )

    elif data.startswith("content:get:"):
        try:
            item_id = int(data.split(":")[2])
        except (ValueError, IndexError):
            return

        await send_owned_content(
            query,
            item_id,
            context,
    )
