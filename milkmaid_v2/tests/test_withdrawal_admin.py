
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from withdrawal_admin import (
    approve_withdrawal_handler,
    reject_withdrawal_handler,
)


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


def make_update(owner_id, args):
    update = MagicMock()
    update.effective_user.id = owner_id
    update.effective_message.reply_text = AsyncMock()

    context = MagicMock()
    context.args = args
    context.bot = MagicMock()

    return update, context


@pytest.mark.asyncio
async def test_approve_withdrawal_calculates_zar():
    withdrawal = SimpleNamespace(
        id=12,
        stars_amount=500,
        status="pending",
        zar_amount=None,
        reviewed_at=None,
    )

    session, database_context = make_database_session([
        make_result(withdrawal)
    ])

    update, context = make_update(12345, ["12"])

    with patch("withdrawal_admin.authorized", return_value=True), \
         patch("withdrawal_admin.SessionLocal", return_value=database_context), \
         patch(
             "withdrawal_admin.notify_withdrawal_status",
             new_callable=AsyncMock,
         ) as notify:

        await approve_withdrawal_handler(update, context)

    assert withdrawal.status == "approved"
    assert withdrawal.zar_amount == Decimal("100")
    assert withdrawal.reviewed_at is not None

    reply = update.effective_message.reply_text.call_args.args[0]
    assert "R100.00" in reply

    notify.assert_awaited_once_with(context.bot, 12)


@pytest.mark.asyncio
async def test_reject_withdrawal_restores_reserved_earnings():
    withdrawal = SimpleNamespace(
        id=12,
        status="pending",
        reviewed_at=None,
        admin_note=None,
        zar_amount=None,
    )

    items = [
        SimpleNamespace(earning_id=101),
        SimpleNamespace(earning_id=102),
    ]

    earning_one = SimpleNamespace(id=101, status="reserved")
    earning_two = SimpleNamespace(id=102, status="reserved")

    session, database_context = make_database_session([
        make_result(withdrawal),
        make_result(items),
        make_result(earning_one),
        make_result(earning_two),
        make_result([]),
    ])

    update, context = make_update(
        12345,
        ["12", "Incorrect", "details"],
    )

    with patch("withdrawal_admin.authorized", return_value=True), \
         patch("withdrawal_admin.SessionLocal", return_value=database_context), \
         patch(
             "withdrawal_admin.notify_withdrawal_status",
             new_callable=AsyncMock,
         ) as notify:

        await reject_withdrawal_handler(update, context)

    assert withdrawal.status == "rejected"
    assert withdrawal.admin_note == "Incorrect details"
    assert earning_one.status == "pending"
    assert earning_two.status == "pending"

    reply = update.effective_message.reply_text.call_args.args[0]
    assert "returned" in reply

    notify.assert_awaited_once_with(context.bot, 12)


@pytest.mark.asyncio
async def test_non_admin_cannot_approve_withdrawal():
    update, context = make_update(99999, ["12"])

    with patch("withdrawal_admin.authorized", return_value=False):
        await approve_withdrawal_handler(update, context)

    reply = update.effective_message.reply_text.call_args.args[0]
    assert "ACCESS DENIED" in reply
