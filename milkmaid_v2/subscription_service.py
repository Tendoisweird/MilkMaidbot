
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from database import SessionLocal
from models import Member, Subscription


async def activate_subscription(
    telegram_id: int,
    package_days: int,
):
    if package_days not in (7, 30):
        raise ValueError("Invalid subscription package")

    async with SessionLocal() as session:
        async with session.begin():
            result = await session.execute(
                select(Member)
                .where(Member.telegram_id == telegram_id)
                .with_for_update()
            )
            member = result.scalar_one_or_none()

            if member is None:
                raise ValueError("Member not found")

            now = datetime.now(timezone.utc)

            result = await session.execute(
                select(Subscription)
                .where(
                    Subscription.member_id == member.id,
                    Subscription.is_active.is_(True),
                    Subscription.expires_at > now,
                )
                .order_by(Subscription.expires_at.desc())
                .with_for_update()
            )

            current = result.scalars().first()

            starts_at = current.expires_at if current else now
            expires_at = starts_at + timedelta(days=package_days)

            if current:
                current.is_active = False

            subscription = Subscription(
                member_id=member.id,
                package_days=package_days,
                starts_at=starts_at,
                expires_at=expires_at,
                is_active=True,
            )

            session.add(subscription)

        return subscription


async def get_active_subscription(telegram_id: int):
    async with SessionLocal() as session:
        result = await session.execute(
            select(Member).where(
                Member.telegram_id == telegram_id
            )
        )
        member = result.scalar_one_or_none()

        if member is None:
            return None

        now = datetime.now(timezone.utc)

        result = await session.execute(
            select(Subscription)
            .where(
                Subscription.member_id == member.id,
                Subscription.is_active.is_(True),
                Subscription.starts_at <= now,
                Subscription.expires_at > now,
            )
            .order_by(Subscription.expires_at.desc())
        )

        return result.scalars().first()
