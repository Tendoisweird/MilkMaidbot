
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from admin_handlers import admin_handler
from member_admin import (
    subscribers_handler,
    stats_handler,
    member_handler,
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "handler",
    [
        admin_handler,
        subscribers_handler,
        stats_handler,
        member_handler,
    ],
)
async def test_non_admin_is_denied_access(handler):
    update = MagicMock()
    update.effective_user.id = 99999
    update.effective_message.reply_text = AsyncMock()

    context = MagicMock()
    context.args = []

    with patch(
        "admin_handlers.is_admin",
        return_value=False,
    ), patch(
        "member_admin.authorized",
        return_value=False,
    ):
        await handler(update, context)

    update.effective_message.reply_text.assert_awaited_once()

    reply = update.effective_message.reply_text.call_args.args[0]
    assert "authorized" in reply.lower() or "access denied" in reply.lower()


@pytest.mark.asyncio
async def test_admin_authorization():
    with patch("admin_handlers.settings") as settings:
        settings.OWNER_ID = 12345

        from admin_handlers import is_admin

        assert is_admin(12345) is True
        assert is_admin(99999) is False


@pytest.mark.asyncio
async def test_member_admin_authorization():
    with patch("member_admin.settings") as settings:
        settings.OWNER_ID = 12345

        from member_admin import authorized

        assert authorized(12345) is True
        assert authorized(99999) is False
