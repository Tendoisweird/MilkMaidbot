
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from subscription_service import activate_subscription


@pytest.mark.asyncio
async def test_reject_invalid_package():
    with pytest.raises(ValueError, match="Invalid subscription package"):
        await activate_subscription(123456, 14)


@pytest.mark.asyncio
@pytest.mark.parametrize("days", [7, 30])
async def test_new_subscription_duration(days):
    member = SimpleNamespace(id=1)

    member_result = MagicMock()
    member_result.scalar_one_or_none.return_value = member

    subscription_result = MagicMock()
    subscription_result.scalars.return_value.first.return_value = None

    session = MagicMock()
    session.execute = AsyncMock(
        side_effect=[member_result, subscription_result]
    )
    session.add = MagicMock()
    session.commit = AsyncMock()

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=session)
    session_context.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "subscription_service.SessionLocal",
        return_value=session_context,
    ):
        result = await activate_subscription(123456, days)

    assert result.package_days == days
    assert result.is_active is True
    assert result.expires_at - result.starts_at == timedelta(days=days)
    session.add.assert_called_once_with(result)
    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_existing_subscription_is_extended():
    now = datetime.now(timezone.utc)
    old_expiry = now + timedelta(days=3)

    member = SimpleNamespace(id=1)

    current = SimpleNamespace(
        expires_at=old_expiry,
        is_active=True,
    )

    member_result = MagicMock()
    member_result.scalar_one_or_none.return_value = member

    subscription_result = MagicMock()
    subscription_result.scalars.return_value.first.return_value = current

    session = MagicMock()
    session.execute = AsyncMock(
        side_effect=[member_result, subscription_result]
    )
    session.add = MagicMock()
    session.commit = AsyncMock()

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=session)
    session_context.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "subscription_service.SessionLocal",
        return_value=session_context,
    ):
        result = await activate_subscription(123456, 7)

    assert current.is_active is False
    assert result.starts_at == old_expiry
    assert result.expires_at == old_expiry + timedelta(days=7)
    assert result.is_active is True
    session.commit.assert_awaited_once()
