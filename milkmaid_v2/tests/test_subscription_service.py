
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from subscription_service import activate_subscription


def make_session(results):
    session = MagicMock()
    session.execute = AsyncMock(side_effect=results)
    session.add = MagicMock()

    transaction = MagicMock()
    transaction.__aenter__ = AsyncMock(return_value=None)
    transaction.__aexit__ = AsyncMock(return_value=False)
    session.begin.return_value = transaction

    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=session)
    context.__aexit__ = AsyncMock(return_value=False)

    return session, context, transaction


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

    session, context, transaction = make_session(
        [member_result, subscription_result]
    )

    with patch(
        "subscription_service.SessionLocal",
        return_value=context,
    ):
        result = await activate_subscription(123456, days)

    assert result.package_days == days
    assert result.is_active is True
    assert result.expires_at - result.starts_at == timedelta(days=days)

    session.add.assert_called_once_with(result)
    transaction.__aenter__.assert_awaited_once()
    transaction.__aexit__.assert_awaited_once()


@pytest.mark.asyncio
async def test_existing_subscription_is_extended():
    old_expiry = datetime.now(timezone.utc) + timedelta(days=3)

    member = SimpleNamespace(id=1)

    current = SimpleNamespace(
        expires_at=old_expiry,
        is_active=True,
    )

    member_result = MagicMock()
    member_result.scalar_one_or_none.return_value = member

    subscription_result = MagicMock()
    subscription_result.scalars.return_value.first.return_value = current

    session, context, transaction = make_session(
        [member_result, subscription_result]
    )

    with patch(
        "subscription_service.SessionLocal",
        return_value=context,
    ):
        result = await activate_subscription(123456, 7)

    assert current.is_active is False
    assert result.starts_at == old_expiry
    assert result.expires_at == old_expiry + timedelta(days=7)
    assert result.is_active is True

    session.add.assert_called_once_with(result)
    transaction.__aenter__.assert_awaited_once()
    transaction.__aexit__.assert_awaited_once()
