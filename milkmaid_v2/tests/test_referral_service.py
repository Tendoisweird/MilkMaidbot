
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from referral_service import record_referral_commission


def make_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    return result


def make_session(results):
    session = MagicMock()
    session.execute = AsyncMock(side_effect=results)
    session.add = MagicMock()
    session.commit = AsyncMock()
    session.rollback = AsyncMock()

    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=session)
    context.__aexit__ = AsyncMock(return_value=False)

    return session, context


@pytest.mark.asyncio
async def test_referral_commission_calculation():
    payment = SimpleNamespace(
        id=10,
        member_id=20,
        amount=150,
        currency="XTR",
        status="paid",
    )

    referral = SimpleNamespace(id=30)

    session, context = make_session([
        make_result(payment),
        make_result(referral),
        make_result(None),
    ])

    with patch(
        "referral_service.SessionLocal",
        return_value=context,
    ):
        result = await record_referral_commission(10)

    assert result is True

    earning = session.add.call_args.args[0]

    assert earning.referral_id == 30
    assert earning.payment_id == 10
    assert earning.amount == 15
    assert earning.currency == "XTR"
    assert earning.commission_percent == 10
    assert earning.status == "pending"

    session.commit.assert_awaited_once()


@pytest.mark.asyncio
async def test_duplicate_referral_earning_is_rejected():
    payment = SimpleNamespace(
        id=10,
        member_id=20,
        amount=150,
        currency="XTR",
        status="paid",
    )

    referral = SimpleNamespace(id=30)
    existing_earning = SimpleNamespace(id=99)

    session, context = make_session([
        make_result(payment),
        make_result(referral),
        make_result(existing_earning),
    ])

    with patch(
        "referral_service.SessionLocal",
        return_value=context,
    ):
        result = await record_referral_commission(10)

    assert result is False
    session.add.assert_not_called()
    session.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_payment_without_referral_gets_no_commission():
    payment = SimpleNamespace(
        id=10,
        member_id=20,
        amount=150,
        currency="XTR",
        status="paid",
    )

    session, context = make_session([
        make_result(payment),
        make_result(None),
    ])

    with patch(
        "referral_service.SessionLocal",
        return_value=context,
    ):
        result = await record_referral_commission(10)

    assert result is False
    session.add.assert_not_called()
    session.commit.assert_not_awaited()
