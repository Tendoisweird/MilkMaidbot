import pytest
from sqlalchemy import inspect

from database import engine, init_database


@pytest.mark.asyncio
async def test_postgres_database_initializes_all_tables():
    try:
        await init_database()

        async with engine.connect() as connection:
            table_names = await connection.run_sync(
                lambda conn: set(inspect(conn).get_table_names())
            )

        expected_tables = {
            "members",
            "subscriptions",
            "payments",
            "wallet_transactions",
            "referrals",
            "referral_earnings",
            "referral_withdrawals",
            "referral_withdrawal_items",
        }

        assert expected_tables.issubset(table_names)
    finally:
        await engine.dispose()
