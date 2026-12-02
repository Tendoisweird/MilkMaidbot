
import logging

from telegram.ext import ContextTypes

from expiry_service import (
    get_expired_member_ids,
    deactivate_expired_subscriptions,
)
from channel_service import remove_channel_member


logger = logging.getLogger(__name__)


async def check_expired_members(
    context: ContextTypes.DEFAULT_TYPE,
):
    bot = context.bot

    telegram_ids = await get_expired_member_ids()

    for telegram_id in telegram_ids:
        try:
            await remove_channel_member(bot, telegram_id)

            await deactivate_expired_subscriptions(telegram_id)

            logger.info(
                "Expired subscription processed for user %s",
                telegram_id,
            )

        except Exception:
            logger.exception(
                "Could not process expired member %s",
                telegram_id,
            )
