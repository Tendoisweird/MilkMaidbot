
from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select

from telegram_auth import validate_telegram_init_data
from member_service import register_member
from subscription_service import get_active_subscription
from database import SessionLocal
from models import ContentItem


app = FastAPI(
    title="MILK MAID Mini App API",
    version="1.1.0",
)


WEBAPP_FILE = Path(__file__).parent / "webapp" / "index.html"


def authenticate(init_data: str):
    try:
        return validate_telegram_init_data(init_data)
    except ValueError as exc:
        raise HTTPException(
            status_code=401,
            detail="Telegram authentication failed",
        ) from exc


@app.get("/")
async def mini_app_home():
    if not WEBAPP_FILE.is_file():
        raise HTTPException(
            status_code=404,
            detail="Mini App homepage not found",
        )

    return FileResponse(WEBAPP_FILE)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "service": "MILK MAID Mini App",
    }


@app.get("/api/me")
async def get_me(
    authorization: str = Header(default=""),
):
    if not authorization.startswith("tma "):
        raise HTTPException(
            status_code=401,
            detail="Missing Telegram authentication",
        )

    user = authenticate(authorization[4:])

    telegram_user = SimpleNamespace(
        id=int(user["id"]),
        username=user.get("username"),
        first_name=user.get("first_name"),
    )

    member = await register_member(telegram_user)

    if member.is_blocked:
        raise HTTPException(
            status_code=403,
            detail="This account is blocked",
        )

    subscription = await get_active_subscription(
        member.telegram_id
    )

    return {
        "member": {
            "id": member.id,
            "telegram_id": member.telegram_id,
            "first_name": member.first_name,
            "username": member.username,
        },
        "subscription": {
            "active": subscription is not None,
            "package_days": (
                subscription.package_days
                if subscription else None
            ),
            "expires_at": (
                subscription.expires_at.isoformat()
                if subscription else None
            ),
        },
    }


@app.get("/api/content")
async def get_content(
    authorization: str = Header(default=""),
):
    if not authorization.startswith("tma "):
        raise HTTPException(
            status_code=401,
            detail="Missing Telegram authentication",
        )

    user = authenticate(authorization[4:])

    telegram_user = SimpleNamespace(
        id=int(user["id"]),
        username=user.get("username"),
        first_name=user.get("first_name"),
    )

    member = await register_member(telegram_user)

    if member.is_blocked:
        raise HTTPException(
            status_code=403,
            detail="This account is blocked",
        )

    async with SessionLocal() as session:
        result = await session.execute(
            select(ContentItem)
            .where(ContentItem.is_active.is_(True))
            .order_by(ContentItem.id.desc())
        )

        items = result.scalars().all()

    return {
        "items": [
            {
                "id": item.id,
                "title": item.title,
                "description": item.description,
                "content_type": item.content_type,
                "price_stars": item.price_stars,
                "is_public_preview": item.is_public_preview,
                "preview_available": bool(item.preview_file_id),
                "preview_type": item.preview_type,
            }
            for item in items
        ]
    }
