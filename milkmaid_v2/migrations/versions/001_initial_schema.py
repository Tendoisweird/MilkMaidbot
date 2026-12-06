
"""Additive migration for check-in wallets, referral transfers and sessions.

This migration creates only new tables. It does not alter or delete
existing member, subscription, payment or referral records.

Revision ID: 001_additive_features
Revises: None
"""

from alembic import op
import sqlalchemy as sa


revision = "001_additive_features"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "daily_checkin_wallets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "member_id",
            sa.Integer(),
            sa.ForeignKey("members.id"),
            nullable=False,
        ),
        sa.Column(
            "balance_stars",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.CheckConstraint(
            "balance_stars >= 0",
            name="ck_checkin_wallet_nonnegative",
        ),
    )
    op.create_index(
        "ix_daily_checkin_wallets_member_id",
        "daily_checkin_wallets",
        ["member_id"],
        unique=True,
    )

    op.create_table(
        "daily_checkin_transactions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "wallet_id",
            sa.Integer(),
            sa.ForeignKey("daily_checkin_wallets.id"),
            nullable=False,
        ),
        sa.Column("amount_stars", sa.Integer(), nullable=False),
        sa.Column("transaction_type", sa.String(length=40), nullable=False),
        sa.Column(
            "description",
            sa.Text(),
            nullable=False,
            server_default="",
        ),
        sa.Column("reference", sa.String(length=150), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "reference",
            name="uq_daily_checkin_transactions_reference",
        ),
    )
    op.create_index(
        "ix_daily_checkin_transactions_wallet_id",
        "daily_checkin_transactions",
        ["wallet_id"],
    )

    op.create_table(
        "referral_wallet_transfers",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "member_id",
            sa.Integer(),
            sa.ForeignKey("members.id"),
            nullable=False,
        ),
        sa.Column(
            "checkin_transaction_id",
            sa.Integer(),
            sa.ForeignKey("daily_checkin_transactions.id"),
            nullable=False,
        ),
        sa.Column("checkin_stars", sa.Integer(), nullable=False),
        sa.Column(
            "referral_stars",
            sa.Numeric(12, 2),
            nullable=False,
        ),
        sa.Column(
            "conversion_rate",
            sa.Integer(),
            nullable=False,
            server_default="5",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "checkin_transaction_id",
            name="uq_referral_wallet_transfers_checkin_transaction_id",
        ),
    )
    op.create_index(
        "ix_referral_wallet_transfers_member_id",
        "referral_wallet_transfers",
        ["member_id"],
    )

    op.create_table(
        "session_bookings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "member_id",
            sa.Integer(),
            sa.ForeignKey("members.id"),
            nullable=False,
        ),
        sa.Column("service_type", sa.String(length=20), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column(
            "scheduled_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "timezone_name",
            sa.String(length=60),
            nullable=False,
            server_default="Africa/Johannesburg",
        ),
        sa.Column("price_zar", sa.Numeric(12, 2), nullable=False),
        sa.Column("price_stars", sa.Integer(), nullable=False),
        sa.Column(
            "payment_currency",
            sa.String(length=10),
            nullable=False,
            server_default="XTR",
        ),
        sa.Column(
            "telegram_charge_id",
            sa.String(length=150),
            nullable=True,
        ),
        sa.Column(
            "payment_status",
            sa.String(length=20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("member_note", sa.Text(), nullable=True),
        sa.Column("admin_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "telegram_charge_id",
            name="uq_session_bookings_telegram_charge_id",
        ),
    )
    op.create_index(
        "ix_session_bookings_member_id",
        "session_bookings",
        ["member_id"],
    )
    op.create_index(
        "ix_session_bookings_scheduled_at",
        "session_bookings",
        ["scheduled_at"],
    )
    op.create_index(
        "ix_session_bookings_payment_status",
        "session_bookings",
        ["payment_status"],
    )
    op.create_index(
        "ix_session_bookings_status",
        "session_bookings",
        ["status"],
    )


def downgrade():
    op.drop_table("session_bookings")
    op.drop_table("referral_wallet_transfers")
    op.drop_table("daily_checkin_transactions")
    op.drop_table("daily_checkin_wallets")

