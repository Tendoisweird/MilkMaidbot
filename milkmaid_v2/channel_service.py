
from config import settings


async def create_member_invite(bot, expires_at):
    """Create a single-use private channel invitation."""

    invite = await bot.create_chat_invite_link(
        chat_id=settings.CHANNEL_ID,
        expire_date=expires_at,
        member_limit=1,
    )

    return invite.invite_link


async def remove_channel_member(bot, telegram_id):
    """Remove an expired member while allowing future rejoining."""

    await bot.ban_chat_member(
        chat_id=settings.CHANNEL_ID,
        user_id=telegram_id,
    )

    await bot.unban_chat_member(
        chat_id=settings.CHANNEL_ID,
        user_id=telegram_id,
        only_if_banned=True,
    )
