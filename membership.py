from config import channel_id
from subscription_clock import get_expired_members, mark_member_expired


async def remove_expired_members(bot):
    results = {"removed": [], "failed": []}
    for user_id in get_expired_members():
        try:
            # Ban then immediately unban: removes access but permits future rejoining.
            await bot.ban_chat_member(chat_id=channel_id(), user_id=user_id)
            await bot.unban_chat_member(
                chat_id=channel_id(), user_id=user_id, only_if_banned=True
            )
            mark_member_expired(user_id)
            results["removed"].append(user_id)
        except Exception as exc:
            results["failed"].append((user_id, str(exc)))
    return results
