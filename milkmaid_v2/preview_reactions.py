from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from database import SessionLocal
from models import Member, ContentItem, ContentReaction


REACTIONS = {
    "like": "👍 Like",
    "love": "❤️ Love",
    "hot": "🔥 Hot",
    "dislike": "👎 Dislike",
}


async def get_reaction_summary(item_id, telegram_id):
    async with SessionLocal() as session:
        member_result = await session.execute(
            select(Member.id).where(Member.telegram_id == telegram_id)
        )
        member_id = member_result.scalar_one_or_none()

        counts_result = await session.execute(
            select(
                ContentReaction.reaction_type,
                func.count(ContentReaction.id),
            )
            .where(ContentReaction.content_item_id == item_id)
            .group_by(ContentReaction.reaction_type)
        )

        counts = {
            reaction: count
            for reaction, count in counts_result.all()
        }

        selected = None

        if member_id is not None:
            selected_result = await session.execute(
                select(ContentReaction.reaction_type).where(
                    ContentReaction.member_id == member_id,
                    ContentReaction.content_item_id == item_id,
                )
            )
            selected = selected_result.scalar_one_or_none()

        return counts, selected


def preview_reaction_keyboard(item_id, counts, selected=None):
    buttons = []

    for reaction, label in REACTIONS.items():
        count = counts.get(reaction, 0)
        mark = " ✓" if selected == reaction else ""

        buttons.append(
            InlineKeyboardButton(
                f"{label} · {count}{mark}",
                callback_data=f"previewreact:{item_id}:{reaction}",
            )
        )

    return InlineKeyboardMarkup([
        buttons[:2],
        buttons[2:],
    ])


async def save_preview_reaction(telegram_id, item_id, reaction):
    if reaction not in REACTIONS:
        return None

    try:
        async with SessionLocal() as session:
            async with session.begin():
                item_result = await session.execute(
                    select(ContentItem).where(
                        ContentItem.id == item_id,
                        ContentItem.is_active.is_(True),
                        ContentItem.is_public_preview.is_(True),
                        ContentItem.preview_file_id.is_not(None),
                        ContentItem.preview_type.in_(("photo", "video")),
                    )
                )

                if item_result.scalar_one_or_none() is None:
                    return None

                member_result = await session.execute(
                    select(Member)
                    .where(Member.telegram_id == telegram_id)
                    .with_for_update()
                )

                member = member_result.scalar_one_or_none()

                if member is None:
                    return None

                existing_result = await session.execute(
                    select(ContentReaction)
                    .where(
                        ContentReaction.member_id == member.id,
                        ContentReaction.content_item_id == item_id,
                    )
                    .with_for_update()
                )

                existing = existing_result.scalar_one_or_none()

                if existing is None:
                    session.add(
                        ContentReaction(
                            member_id=member.id,
                            content_item_id=item_id,
                            reaction_type=reaction,
                        )
                    )
                else:
                    existing.reaction_type = reaction

        return await get_reaction_summary(item_id, telegram_id)

    except IntegrityError:
        return await get_reaction_summary(item_id, telegram_id)


async def preview_reaction_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    query = update.callback_query

    try:
        _, item_id_text, reaction = query.data.split(":")
        item_id = int(item_id_text)
    except (ValueError, IndexError):
        await query.answer("Invalid reaction.")
        return

    if reaction not in REACTIONS:
        await query.answer("Invalid reaction.")
        return

    result = await save_preview_reaction(
        query.from_user.id,
        item_id,
        reaction,
    )

    if result is None:
        await query.answer("This preview is no longer available.")
        return

    counts, selected = result

    await query.message.edit_reply_markup(
        reply_markup=preview_reaction_keyboard(
            item_id,
            counts,
            selected,
        )
    )

    await query.answer("Reaction saved!")
