
from datetime import timezone

from config import settings


async def create_member_invite(bot, expires_at):
    expiry = expires_at

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    invite = await bot.create_chat_invite_link(
        chat_id=settings.CHANNEL_ID,
        expire_date=int(expiry.timestamp()),
        member_limit=1,
        creates_join_request=False,
    )

    return invite.invite_link


async def remove_channel_member(bot, telegram_id: int):
    await bot.ban_chat_member(
        chat_id=settings.CHANNEL_ID,
        user_id=telegram_id,
    )

    await bot.unban_chat_member(
        chat_id=settings.CHANNEL_ID,
        user_id=telegram_id,
        only_if_banned=True,
    )
