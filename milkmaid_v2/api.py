
import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qsl

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from config import settings
from database import SessionLocal
from models import Member, Subscription, ContentItem


logger = logging.getLogger(__name__)

app = FastAPI(
    title="MILK MAID API",
    version="1.0.0",
)

# Serve the Telegram Mini App.
WEBAPP_DIR = Path(__file__).resolve().parent / "webapp"

app.mount(
    "/webapp",
    StaticFiles(directory=str(WEBAPP_DIR), html=True),
    name="webapp",
)


def verify_telegram_init_data(init_data: str) -> dict:
    """Verify Telegram Mini App authentication data."""

    if not init_data:
        raise HTTPException(
            status_code=401,
            detail="Telegram authentication required.",
        )

    try:
        parsed = dict(parse_qsl(init_data, keep_blank_values=True))
        received_hash = parsed.pop("hash", None)

        if not received_hash:
            raise ValueError("Missing authentication hash")

        auth_date = int(parsed.get("auth_date", "0"))
        current_time = time.time()

        if auth_date <= 0 or current_time - auth_date > 86400:
            raise ValueError("Authentication data expired")

        if auth_date > current_time + 60:
            raise ValueError("Invalid authentication date")

        data_check_string = "\n".join(
            f"{key}={value}"
            for key, value in sorted(parsed.items())
        )

        secret_key = hmac.new(
            key=b"WebAppData",
            msg=settings.BOT_TOKEN.encode(),
            digestmod=hashlib.sha256,
        ).digest()

        calculated_hash = hmac.new(
            key=secret_key,
            msg=data_check_string.encode(),
            digestmod=hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(calculated_hash, received_hash):
            raise ValueError("Invalid authentication signature")

        user_data = json.loads(parsed.get("user", "{}"))

        if not user_data.get("id"):
            raise ValueError("Telegram user ID missing")

        return user_data

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired Telegram authentication.",
        )


async def get_authenticated_member(init_data: str):
    """Authenticate a Telegram user and retrieve their member record."""

    telegram_user = verify_telegram_init_data(init_data)
    telegram_id = int(telegram_user["id"])

    async with SessionLocal() as session:
        result = await session.execute(
            select(Member).where(Member.telegram_id == telegram_id)
        )

        member = result.scalar_one_or_none()

        if member is None:
            member = Member(
                telegram_id=telegram_id,
                username=telegram_user.get("username"),
                first_name=telegram_user.get("first_name"),
            )
            session.add(member)
        else:
            member.username = telegram_user.get("username")
            member.first_name = telegram_user.get("first_name")

        await session.commit()
        await session.refresh(member)

        if member.is_blocked:
            raise HTTPException(
                status_code=403,
                detail="This account is restricted.",
            )

        return member


@app.get("/api/health")
async def health():
    return {
        "status": "online",
        "service": "MILK MAID API",
    }


@app.get("/api/me")
async def get_me(
    x_telegram_init_data: str = Header(
        default="",
        alias="X-Telegram-Init-Data",
    ),
):
    member = await get_authenticated_member(x_telegram_init_data)

    async with SessionLocal() as session:
        result = await session.execute(
            select(Subscription)
            .where(
                Subscription.member_id == member.id,
                Subscription.is_active.is_(True),
                Subscription.expires_at > datetime.now(timezone.utc),
            )
            .order_by(Subscription.expires_at.desc())
        )

        subscription = result.scalars().first()

    return {
        "member": {
            "id": member.id,
            "telegram_id": member.telegram_id,
            "username": member.username,
            "first_name": member.first_name,
        },
        "subscription": {
            "active": subscription is not None,
            "package_days": (
                subscription.package_days if subscription else None
            ),
            "expires_at": (
                subscription.expires_at.isoformat()
                if subscription else None
            ),
        },
        "wallets": {
            "daily_checkin_stars": 0,
            "referral_stars": 0,
        },
    }


@app.get("/api/content")
async def get_content(
    x_telegram_init_data: str = Header(
        default="",
        alias="X-Telegram-Init-Data",
    ),
):
    await get_authenticated_member(x_telegram_init_data)

    async with SessionLocal() as session:
        result = await session.execute(
            select(ContentItem)
            .where(ContentItem.is_active.is_(True))
            .order_by(ContentItem.created_at.desc())
        )

        items = result.scalars().all()

        return {
            "content": [
                {
                    "id": item.id,
                    "title": item.title,
                    "description": item.description,
                    "content_type": item.content_type,
                    "price_stars": item.price_stars,
                    "is_public_preview": item.is_public_preview,
                }
                for item in items
            ]
        }


@app.exception_handler(SQLAlchemyError)
async def database_error_handler(request, exc):
    logger.exception("MILK MAID API database error")

    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database temporarily unavailable."
        },
    )
