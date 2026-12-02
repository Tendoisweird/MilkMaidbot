from sqlalchemy import select

from database import SessionLocal
from models import Member


async def register_member(telegram_user):
    async with SessionLocal() as session:
        result = await session.execute(
            select(Member).where(
                Member.telegram_id == telegram_user.id
            )
        )

        member = result.scalar_one_or_none()

        if member is None:
            member = Member(
                telegram_id=telegram_user.id,
                username=telegram_user.username,
                first_name=telegram_user.first_name,
            )
            session.add(member)
        else:
            member.username = telegram_user.username
            member.first_name = telegram_user.first_name

        await session.commit()
        await session.refresh(member)

        return member


async def get_member(telegram_id):
    async with SessionLocal() as session:
        result = await session.execute(
            select(Member).where(
                Member.telegram_id == telegram_id
            )
        )

        return result.scalar_one_or_none()
