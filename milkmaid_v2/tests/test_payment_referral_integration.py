
from datetime import timedelta

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from payment_service import process_star_payment


def make_session():
    session = MagicMock()
    session.execute = AsyncMock()
    session.flush = AsyncMock()
    session.add_all = MagicMock()

    transaction = MagicMock()
    transaction.__aenter__ = AsyncMock()
    transaction.__aexit__ = AsyncMock(return_value=False)

    session.begin.return_value = transaction

    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=session)
    session_context.__aexit__ = AsyncMock(return_value=False)

    return session, session_context


@pytest.mark.asyncio
async def test_successful_payment_records_referral_commission():
    successful_payment = MagicMock()
    successful_payment.currency = "XTR"
    successful_payment.total_amount = 100
    successful_payment.telegram_payment_charge_id = "charge_123"

    session, session_context = make_session()

    member = MagicMock()
    member.id = 1

    member_result = MagicMock()
    member_result.scalar_one_or_none.return_value = member

    no_payment = MagicMock()
    no_payment.scalar_one_or_none.return_value = None

    no_subscription = MagicMock()
    no_subscription.scalars.return_value.first.return_value = None

    session.execute.side_effect = [
        member_result,
        no_payment,
        no_subscription,
    ]

    def add_records(records):
        records[0].id = 55

    session.add_all.side_effect = add_records

    with patch("payment_service.settings") as settings, \
         patch("payment_service.SessionLocal") as session_local, \
         patch(
             "payment_service.record_referral_commission",
             new_callable=AsyncMock,
         ) as record_commission:

        settings.SUBSCRIPTION_7_DAY_STARS = 100
        settings.SUBSCRIPTION_30_DAY_STARS = 300

        session_local.return_value = session_context

        result = await process_star_payment(
            telegram_id=12345,
            package_days=7,
            successful_payment=successful_payment,
        )

    assert isinstance(result, dict)
    assert result["queued"] is False
    assert result["expires_at"] - result["starts_at"] == timedelta(days=7)

    record_commission.assert_awaited_once_with(55)


@pytest.mark.asyncio
async def test_duplicate_payment_does_not_record_referral_commission():
    successful_payment = MagicMock()
    successful_payment.currency = "XTR"
    successful_payment.total_amount = 100
    successful_payment.telegram_payment_charge_id = "charge_duplicate"

    session, session_context = make_session()

    member = MagicMock()
    member.id = 1

    member_result = MagicMock()
    member_result.scalar_one_or_none.return_value = member

    existing_payment = MagicMock()

    existing_result = MagicMock()
    existing_result.scalar_one_or_none.return_value = existing_payment

    session.execute.side_effect = [
        member_result,
        existing_result,
    ]

    with patch("payment_service.settings") as settings, \
         patch("payment_service.SessionLocal") as session_local, \
         patch(
             "payment_service.record_referral_commission",
             new_callable=AsyncMock,
         ) as record_commission:

        settings.SUBSCRIPTION_7_DAY_STARS = 100
        settings.SUBSCRIPTION_30_DAY_STARS = 300

        session_local.return_value = session_context

        result = await process_star_payment(
            telegram_id=12345,
            package_days=7,
            successful_payment=successful_payment,
        )

    assert result is False
    record_commission.assert_not_awaited()
