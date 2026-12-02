
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from payment_service import process_star_payment
from config import settings


def make_payment(
    currency="XTR",
    amount=None,
):
    if amount is None:
        amount = settings.SUBSCRIPTION_7_DAY_STARS

    return SimpleNamespace(
        currency=currency,
        total_amount=amount,
        telegram_payment_charge_id="TEST_CHARGE_001",
    )


@pytest.mark.asyncio
async def test_reject_invalid_package():
    payment = make_payment()

    with pytest.raises(ValueError, match="Invalid subscription package"):
        await process_star_payment(
            123456,
            14,
            payment,
        )


@pytest.mark.asyncio
async def test_reject_wrong_currency():
    payment = make_payment(currency="USD")

    with pytest.raises(ValueError, match="Invalid payment currency"):
        await process_star_payment(
            123456,
            7,
            payment,
        )


@pytest.mark.asyncio
async def test_reject_incorrect_amount():
    payment = make_payment(amount=999999)

    with pytest.raises(ValueError, match="Incorrect payment amount"):
        await process_star_payment(
            123456,
            7,
            payment,
        )


@pytest.mark.asyncio
async def test_invalid_payment_does_not_access_database():
    payment = make_payment(currency="USD")

    with patch("payment_service.SessionLocal") as session_mock:
        with pytest.raises(ValueError):
            await process_star_payment(
                123456,
                7,
                payment,
            )

        session_mock.assert_not_called()
