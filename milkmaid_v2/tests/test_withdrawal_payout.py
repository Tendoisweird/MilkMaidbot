
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from withdrawal_admin import paid_withdrawal_handler


def make_result(value):
    result = MagicMock()
    result.scalar_one_or_none.return_value = value
    result.scalars.return_value.all.return_value = value
    return result


def make_database_session(results):
    session = MagicMock()
    session.execute = AsyncMock(side_effect=results)

    transaction = MagicMock()
    transaction.__aenter__ = AsyncMock()
    transaction.__aexit__ = AsyncMock(return_value=False)
    session.begin.return_value = transaction

    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=session)
    context.__aexit__ = AsyncMock(return_value=False)

    return session, context


def make_update(args):
    update = MagicMock()
    update.effective_user.id = 12345
    update.effective_message.reply_text = AsyncMock()

    context = MagicMock()
    context.args = args
    context.bot = MagicMock()

    return update, context


@pytest.mark.asyncio
async def test_approved_withdrawal_is_marked_paid():
    withdrawal = SimpleNamespace(
        id=12,
        stars_amount=500,
        zar_amount=Decimal("100.00"),
        status="approved",
        payment_reference=None,
        paid_at=None,
    )

    items = [SimpleNamespace(earning_id=101)]

    earning = SimpleNamespace(
        id=101,
        status="reserved",
    )

    session, database_context = make_database_session([
        make_result(withdrawal),
        make_result(items),
        make_result([]),
        make_result(earning),
    ])

    update, context = make_update(["12", "BANK-REF-123"])

    with patch("withdrawal_admin.authorized", return_value=True), \
         patch("withdrawal_admin.SessionLocal", return_value=database_context), \
         patch(
             "withdrawal_admin.notify_withdrawal_status",
             new_callable=AsyncMock,
         ) as notify:

        await paid_withdrawal_handler(update, context)

    assert withdrawal.status == "paid"
    assert withdrawal.payment_reference == "BANK-REF-123"
    assert withdrawal.paid_at is not None
    assert earning.status == "paid_out"

    reply = update.effective_message.reply_text.call_args.args[0]
    assert "R100.00" in reply
    assert "BANK-REF-123" in reply

    notify.assert_awaited_once_with(context.bot, 12)


@pytest.mark.asyncio
async def test_pending_withdrawal_cannot_be_marked_paid():
    withdrawal = SimpleNamespace(
        id=12,
        status="pending",
        zar_amount=None,
    )

    session, database_context = make_database_session([
        make_result(withdrawal)
    ])

    update, context = make_update(["12", "BANK-REF-123"])

    with patch("withdrawal_admin.authorized", return_value=True), \
         patch("withdrawal_admin.SessionLocal", return_value=database_context), \
         patch(
             "withdrawal_admin.notify_withdrawal_status",
             new_callable=AsyncMock,
         ) as notify:

        await paid_withdrawal_handler(update, context)

    assert withdrawal.status == "pending"

    reply = update.effective_message.reply_text.call_args.args[0]
    assert "Only approved withdrawals" in reply

    notify.assert_not_awaited()
