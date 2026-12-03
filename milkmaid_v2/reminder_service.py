
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from database import SessionLocal
from models import Subscription, Member
from design import brand_message


logger = logging.getLogger(__name__)


async def send_subscription_reminders(bot):
    now = datetime.now(timezone.utc)

    async with SessionLocal() as session:
        result = await session.execute(
            select(Subscription, Member.telegram_id)
            .join(Member, Subscription.member_id == Member.id)
            .where(
                Subscription.is_active.is_(True),
                Subscription.package_days == 30,
                Subscription.expires_at > now,
            )
        )

        records = result.all()

        for subscription, telegram_id in records:
            starts_at = subscription.starts_at

            if starts_at.tzinfo is None:
                starts_at = starts_at.replace(tzinfo=timezone.utc)

            elapsed = now - starts_at
            reminder_day = elapsed.days

            if reminder_day >= 29 and not subscription.reminder_29_sent:
                message = brand_message(
                    "SUBSCRIPTION EXPIRING",
                    "This is your final reminder.\n\n"
                    "Your MILK MAID subscription expires soon. "
                    "Renew now to keep your premium access.",
                )
                reminder_type = 29

            elif reminder_day >= 25 and not subscription.reminder_25_sent:
                message = brand_message(
                    "SUBSCRIPTION REMINDER",
                    "Your MILK MAID subscription is nearing its end.\n\n"
                    "You have approximately 5 days remaining. "
                    "Renew early to keep your premium access.",
                )
                reminder_type = 25

            else:
                continue

            try:
                await bot.send_message(
                    chat_id=telegram_id,
                    text=message,
                )

                if reminder_type == 29:
                    subscription.reminder_29_sent = True
                else:
                    subscription.reminder_25_sent = True

                await session.commit()

            except Exception:
                logger.exception(
                    "Could not send subscription reminder to %s",
                    telegram_id,
                )
