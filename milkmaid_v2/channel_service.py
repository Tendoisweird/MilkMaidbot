
from datetime import datetime, timezone

from config import settings


async def create_member_invite(bot, expires_at):
    expiry = expires_at

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    expiry_timestamp = int(expiry.timestamp())

    invite = await bot.create_chat_invite_link(
        chat_id=settings.CHANNEL_ID,
        expire_date=expiry_timestamp,
        member_limit=1,
        creates_join_request=False,
    )

    return invite.invite_link
