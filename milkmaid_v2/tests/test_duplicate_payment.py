
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from payment_service import process_star_payment
from config import settings


@pytest.mark.asyncio
async def test_duplicate_payment_is_rejected():
    payment = SimpleNamespace(
        currency="XTR",
        total_amount=settings.SUBSCRIPTION_7_DAY_STARS,
        telegram_payment_charge_id="DUPLICATE_TEST_001",
    )

    # Mock the database session.
    session = MagicMock()
    session.begin.return_value.__aenter__ = AsyncMock()
    session.begin.return_value.__aexit__ = AsyncMock()

    member = SimpleNamespace(id=1)

    member_result = MagicMock()
    member_result.scalar_one_or_none.return_value = member

    duplicate_result = MagicMock()
    duplicate_result.scalar_one_or_none.return_value = SimpleNamespace(
        id=99
    )

    session.execute = AsyncMock(
        side_effect=[member_result, duplicate_result]
    )

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=session)
    session_context.__aexit__ = AsyncMock(return_value=False)

    with patch(
        "payment_service.SessionLocal",
        return_value=session_context,
    ):
        with patch(
            "payment_service.record_referral_commission",
            new_callable=AsyncMock,
        ) as commission_mock:

            result = await process_star_payment(
                123456,
                7,
                payment,
            )

            assert result is False
            commission_mock.assert_not_called()

    # Only the member lookup and duplicate-payment lookup should run.
    assert session.execute.await_count == 2
