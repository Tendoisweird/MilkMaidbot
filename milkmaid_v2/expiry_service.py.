
from datetime import datetime, timezone

from sqlalchemy import select

from database import SessionLocal
from models import Subscription, Member


async def get_expired_member_ids():
    now = datetime.now(timezone.utc)

    async with SessionLocal() as session:
        result = await session.execute(
            select(Member.telegram_id)
            .join(Subscription, Subscription.member_id == Member.id)
            .where(
                Subscription.is_active.is_(True),
                Subscription.expires_at <= now,
            )
            .distinct()
        )

        return result.scalars().all()


async def deactivate_expired_subscriptions(telegram_id: int):
    now = datetime.now(timezone.utc)

    async with SessionLocal() as session:
        result = await session.execute(
            select(Subscription)
            .join(Member, Subscription.member_id == Member.id)
            .where(
                Member.telegram_id == telegram_id,
                Subscription.is_active.is_(True),
                Subscription.expires_at <= now,
            )
        )

        expired = result.scalars().all()

        for subscription in expired:
            subscription.is_active = False

        await session.commit()

        return len(expired)
