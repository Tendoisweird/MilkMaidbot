
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from expiry_service import (
    get_expired_member_ids,
    deactivate_expired_subscriptions,
)


@pytest.mark.asyncio
async def test_get_expired_member_ids():
    session = MagicMock()

    result = MagicMock()
    result.scalars.return_value.all.return_value = [111, 222]

    session.execute = AsyncMock(return_value=result)

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=session)
    session_context.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "expiry_service.SessionLocal",
        return_value=session_context,
    ):
        expired_ids = await get_expired_member_ids()

    assert expired_ids == [111, 222]


@pytest.mark.asyncio
async def test_deactivate_expired_subscriptions():
    expired_one = SimpleNamespace(is_active=True)
    expired_two = SimpleNamespace(is_active=True)

    session = MagicMock()

    result = MagicMock()
    result.scalars.return_value.all.return_value = [
        expired_one,
        expired_two,
    ]

    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=session)
    session_context.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "expiry_service.SessionLocal",
        return_value=session_context,
    ):
        count = await deactivate_expired_subscriptions(123456)

    assert count == 2
    assert expired_one.is_active is False
    assert expired_two.is_active is False
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_no_expired_subscriptions():
    session = MagicMock()

    result = MagicMock()
    result.scalars.return_value.all.return_value = []

    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=session)
    session_context.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "expiry_service.SessionLocal",
        return_value=session_context,
    ):
        count = await deactivate_expired_subscriptions(123456)

    assert count == 0
    session.commit.assert_awaited_once()
