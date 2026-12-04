from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def utc_now():
    return datetime.now(timezone.utc)


class Member(Base):
    __tablename__ = "members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(
        BigInteger, unique=True, index=True
    )
    username: Mapped[str | None] = mapped_column(String(100), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False)

    subscriptions: Mapped[list["Subscription"]] = relationship(
        back_populates="member"
    )


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    package_days: Mapped[int] = mapped_column(Integer)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    reminder_25_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reminder_29_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    member: Mapped["Member"] = relationship(back_populates="subscriptions")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    package_days: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(10))
    payment_method: Mapped[str] = mapped_column(String(30))
    reference: Mapped[str | None] = mapped_column(
        String(150), nullable=True, unique=True
    )
    status: Mapped[str] = mapped_column(String(30), default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class WalletTransaction(Base):
    __tablename__ = "wallet_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(10))
    transaction_type: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class Referral(Base):
    __tablename__ = "referrals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    referrer_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    referred_member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"), unique=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class ReferralEarning(Base):
    __tablename__ = "referral_earnings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    referral_id: Mapped[int] = mapped_column(ForeignKey("referrals.id"), index=True)
    payment_id: Mapped[int] = mapped_column(
        ForeignKey("payments.id"), unique=True
    )
    amount: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(10))
    commission_percent: Mapped[int] = mapped_column(Integer, default=10)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class ReferralMonthlyBonus(Base):
    """One 10-Star monthly winner bonus, awarded only once per month."""

    __tablename__ = "referral_monthly_bonuses"
    __table_args__ = (
        UniqueConstraint("month_key", name="uq_referral_bonus_month"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"), index=True
    )
    month_key: Mapped[str] = mapped_column(String(7))
    referral_count: Mapped[int] = mapped_column(Integer)
    amount: Mapped[int] = mapped_column(Integer, default=10)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class ReferralWithdrawal(Base):
    __tablename__ = "referral_withdrawals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(ForeignKey("members.id"), index=True)
    stars_amount: Mapped[int] = mapped_column(Integer)
    zar_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    payment_reference: Mapped[str | None] = mapped_column(String(150), nullable=True)
    admin_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ReferralWithdrawalItem(Base):
    __tablename__ = "referral_withdrawal_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    withdrawal_id: Mapped[int] = mapped_column(
        ForeignKey("referral_withdrawals.id"), index=True
    )
    earning_id: Mapped[int] = mapped_column(
        ForeignKey("referral_earnings.id"), index=True
    )


class ReferralWithdrawalBonusItem(Base):
    """Links monthly bonus credits to a withdrawal."""

    __tablename__ = "referral_withdrawal_bonus_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    withdrawal_id: Mapped[int] = mapped_column(
        ForeignKey("referral_withdrawals.id"), index=True
    )
    bonus_id: Mapped[int] = mapped_column(
        ForeignKey("referral_monthly_bonuses.id"), unique=True, index=True
    )


class ContentItem(Base):
    """A photo or video available in the content catalogue."""

    __tablename__ = "content_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text, default="")

    content_file_id: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(20))

    preview_file_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    preview_type: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )

    price_stars: Mapped[int] = mapped_column(Integer)
    is_public_preview: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class ContentPurchase(Base):
    """Permanent ownership of a separately purchased content item."""

    __tablename__ = "content_purchases"
    __table_args__ = (
        UniqueConstraint(
            "member_id",
            "content_item_id",
            name="uq_content_purchase_member_item",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"), index=True
    )
    content_item_id: Mapped[int] = mapped_column(
        ForeignKey("content_items.id"), index=True
    )
    price_stars: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(10), default="XTR")
    telegram_charge_id: Mapped[str] = mapped_column(
        String(150), unique=True
    )
    purchased_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )


class ContentReaction(Base):
    """One reaction per member for each public preview."""

    __tablename__ = "content_reactions"
    __table_args__ = (
        UniqueConstraint(
            "member_id",
            "content_item_id",
            name="uq_content_reaction_member_item",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"),
        index=True,
    )

    content_item_id: Mapped[int] = mapped_column(
        ForeignKey("content_items.id"),
        index=True,
    )

    reaction_type: Mapped[str] = mapped_column(String(20))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
    )


class GiftSubscription(Base):
    """A subscription purchased by one member for another."""

    __tablename__ = "gift_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    sender_member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"),
        index=True,
    )

    recipient_member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"),
        index=True,
    )

    package_days: Mapped[int] = mapped_column(Integer)
    amount: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(10), default="XTR")

    telegram_charge_id: Mapped[str | None] = mapped_column(
        String(150),
        unique=True,
        nullable=True,
    )

    starts_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
    )


class Tip(Base):
    """A voluntary Stars tip sent to MILK MAID."""

    __tablename__ = "tips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    member_id: Mapped[int] = mapped_column(
        ForeignKey("members.id"),
        index=True,
    )

    amount: Mapped[int] = mapped_column(Integer)

    currency: Mapped[str] = mapped_column(
        String(10),
        default="XTR",
    )

    telegram_charge_id: Mapped[str | None] = mapped_column(
        String(150),
        unique=True,
        nullable=True,
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
        index=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
    )
