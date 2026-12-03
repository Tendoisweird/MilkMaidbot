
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

    telegram_charge_id: Mapped[str] = mapped_column(
        String(150),
        unique=True,
    )

    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )

    status: Mapped[str] = mapped_column(
        String(20),
        default="paid",
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
    )
