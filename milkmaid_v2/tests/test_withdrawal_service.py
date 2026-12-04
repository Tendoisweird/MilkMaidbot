from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from withdrawal_service import request_withdrawal


def make_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    result.scalars.return_value.all.return_value = value
    return result


def make_session(results):
    session = MagicMock()
    session.execute = AsyncMock(side_effect=results)
    session.add = MagicMock()
    session.flush = AsyncMock()

    transaction = MagicMock()
    transaction.__aenter__ = AsyncMock()
    transaction.__aexit__ = AsyncMock(return_value=False)
    session.begin.return_value = transaction

    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=session)
    context.__aexit__ = AsyncMock(return_value=False)

    return session, context


@pytest.mark.asyncio
async def test_reject_withdrawal_below_500_stars():
    member = SimpleNamespace(id=1)
    earnings = [
        SimpleNamespace(id=10, amount=499, status="pending")
    ]

    session, context = make_session([
        make_result(member),
        make_result(earnings),
        make_result([]),
    ])

    with patch("withdrawal_service.SessionLocal", return_value=context):
        success, message = await request_withdrawal(123456)

    assert success is False
    assert "Minimum withdrawal: 500 Stars" in message
    assert "499 Stars" in message
    session.add.assert_not_called()


@pytest.mark.asyncio
async def test_accept_withdrawal_at_exactly_500_stars():
    member = SimpleNamespace(id=1)
    earnings = [
        SimpleNamespace(id=10, amount=300, status="pending"),
        SimpleNamespace(id=11, amount=200, status="pending"),
    ]

    session, context = make_session([
        make_result(member),
        make_result(earnings),
        make_result([]),
    ])

    with patch("withdrawal_service.SessionLocal", return_value=context):
        success, message = await request_withdrawal(123456)

    assert success is True
    assert "500 Stars" in message
    assert "R100.00" in message
    assert all(item.status == "reserved" for item in earnings)
    session.flush.assert_awaited_once()
    assert session.add.call_count == 3


@pytest.mark.asyncio
async def test_monthly_bonus_counts_toward_withdrawal_minimum():
    member = SimpleNamespace(id=1)
    earnings = [
        SimpleNamespace(id=10, amount=400, status="pending")
    ]
    bonuses = [
        SimpleNamespace(id=20, amount=100, status="pending")
    ]

    session, context = make_session([
        make_result(member),
        make_result(earnings),
        make_result(bonuses),
    ])

    with patch("withdrawal_service.SessionLocal", return_value=context):
        success, message = await request_withdrawal(123456)

    assert success is True
    assert "500 Stars" in message
    assert "Referral earnings: 400 Stars" in message
    assert "Monthly bonuses: 100 Stars" in message
    assert "R100.00" in message
    assert earnings[0].status == "reserved"
    assert bonuses[0].status == "reserved"
    session.flush.assert_awaited_once()
    assert session.add.call_count == 3


@pytest.mark.asyncio
async def test_reject_withdrawal_when_member_does_not_exist():
    session, context = make_session([
        make_result(None),
    ])

    with patch("withdrawal_service.SessionLocal", return_value=context):
        success, message = await request_withdrawal(123456)

    assert success is False
    assert message == "Member not found."
    session.add.assert_not_called()
