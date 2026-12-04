
import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import Member, ContentItem, ContentPurchase


logger = logging.getLogger(__name__)


async def create_content_item(
    title: str,
    description: str,
    content_file_id: str,
    content_type: str,
    price_stars: int,
    preview_file_id: str | None = None,
    preview_type: str | None = None,
    is_public_preview: bool = False,
):
    if price_stars < 1:
        raise ValueError("Content price must be at least 1 Star.")

    if content_type not in ("photo", "video"):
        raise ValueError("Unsupported content type.")

    if preview_type not in (None, "photo", "video"):
        raise ValueError("Unsupported preview type.")

    if preview_file_id is None:
        is_public_preview = False

    async with SessionLocal() as session:
        item = ContentItem(
            title=title,
            description=description,
            content_file_id=content_file_id,
            content_type=content_type,
            preview_file_id=preview_file_id,
            preview_type=preview_type,
            price_stars=price_stars,
            is_public_preview=is_public_preview,
            is_active=True,
        )

        session.add(item)
        await session.commit()
        await session.refresh(item)

        return item


async def get_content_item(item_id: int):
    """Return active content available for display or sale."""

    async with SessionLocal() as session:
        result = await session.execute(
            select(ContentItem).where(
                ContentItem.id == item_id,
                ContentItem.is_active.is_(True),
            )
        )

        return result.scalar_one_or_none()


async def list_active_content():
    async with SessionLocal() as session:
        result = await session.execute(
            select(ContentItem)
            .where(ContentItem.is_active.is_(True))
            .order_by(ContentItem.created_at.desc())
        )

        return list(result.scalars().all())


async def list_public_previews():
    async with SessionLocal() as session:
        result = await session.execute(
            select(ContentItem)
            .where(
                ContentItem.is_active.is_(True),
                ContentItem.is_public_preview.is_(True),
                ContentItem.preview_file_id.is_not(None),
            )
            .order_by(ContentItem.created_at.desc())
        )

        return list(result.scalars().all())


async def member_owns_content(
    telegram_id: int,
    item_id: int,
):
    async with SessionLocal() as session:
        result = await session.execute(
            select(ContentPurchase.id)
            .join(
                Member,
                ContentPurchase.member_id == Member.id,
            )
            .where(
                Member.telegram_id == telegram_id,
                ContentPurchase.content_item_id == item_id,
            )
        )

        return result.scalar_one_or_none() is not None


async def record_paid_media_purchase(
    telegram_id: int,
    item_id: int,
    payload: str,
):
    """
    Record a purchase reported by Telegram's native paid-media update.

    This function deliberately looks up the content without filtering
    by is_active. A member may have paid before an admin deactivated it.

    Inactive content cannot be newly sold; this exception is only for
    recording a purchase Telegram has already confirmed.
    """

    expected_payload = f"content:{item_id}:{telegram_id}"

    if payload != expected_payload:
        raise ValueError("Invalid paid-media purchase reference.")

    # Fetch by ID without requiring the item to remain active.
    async with SessionLocal() as session:
        result = await session.execute(
            select(ContentItem).where(
                ContentItem.id == item_id,
            )
        )
        item = result.scalar_one_or_none()

    if item is None or item.content_type not in ("photo", "video"):
        raise ValueError("Paid media record could not be found.")

    purchase_reference = f"paidmedia:{payload}"

    try:
        async with SessionLocal() as session:
            async with session.begin():
                member_result = await session.execute(
                    select(Member)
                    .where(Member.telegram_id == telegram_id)
                    .with_for_update()
                )

                member = member_result.scalar_one_or_none()

                if member is None:
                    raise ValueError("Member not found.")

                existing = await session.execute(
                    select(ContentPurchase).where(
                        ContentPurchase.telegram_charge_id
                        == purchase_reference
                    )
                )

                if existing.scalar_one_or_none():
                    return False

                owned = await session.execute(
                    select(ContentPurchase).where(
                        ContentPurchase.member_id == member.id,
                        ContentPurchase.content_item_id == item_id,
                    )
                )

                if owned.scalar_one_or_none():
                    return False

                purchase = ContentPurchase(
                    member_id=member.id,
                    content_item_id=item_id,
                    price_stars=item.price_stars,
                    currency="XTR",
                    telegram_charge_id=purchase_reference,
                )

                session.add(purchase)

        return True

    except IntegrityError:
        logger.warning(
            "Duplicate native paid-media purchase rejected: %s",
            purchase_reference,
        )
        return False


async def record_content_purchase(
    telegram_id: int,
    item_id: int,
    successful_payment,
):
    """Legacy ordinary-invoice purchase recording."""

    item = await get_content_item(item_id)

    if item is None:
        raise ValueError("Content item is unavailable.")

    if successful_payment.currency != "XTR":
        raise ValueError("Invalid payment currency.")

    if successful_payment.total_amount != item.price_stars:
        raise ValueError("Incorrect payment amount.")

    charge_id = successful_payment.telegram_payment_charge_id

    try:
        async with SessionLocal() as session:
            async with session.begin():
                member_result = await session.execute(
                    select(Member)
                    .where(Member.telegram_id == telegram_id)
                    .with_for_update()
                )

                member = member_result.scalar_one_or_none()

                if member is None:
                    raise ValueError("Member not found.")

                existing = await session.execute(
                    select(ContentPurchase).where(
                        ContentPurchase.telegram_charge_id == charge_id
                    )
                )

                if existing.scalar_one_or_none():
                    return False

                owned = await session.execute(
                    select(ContentPurchase).where(
                        ContentPurchase.member_id == member.id,
                        ContentPurchase.content_item_id == item_id,
                    )
                )

                if owned.scalar_one_or_none():
                    return False

                purchase = ContentPurchase(
                    member_id=member.id,
                    content_item_id=item_id,
                    price_stars=successful_payment.total_amount,
                    currency="XTR",
                    telegram_charge_id=charge_id,
                )

                session.add(purchase)

        return True

    except IntegrityError:
        logger.warning(
            "Duplicate content purchase rejected: %s",
            charge_id,
        )
        return False
