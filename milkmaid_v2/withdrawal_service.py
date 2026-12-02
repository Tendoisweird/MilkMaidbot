
from sqlalchemy import select

from database import SessionLocal
from models import (
    Member,
    Referral,
    ReferralEarning,
    ReferralWithdrawal,
    ReferralWithdrawalItem,
)


MINIMUM_WITHDRAWAL_STARS = 500


async def request_withdrawal(telegram_id: int):
    async with SessionLocal() as session:
        async with session.begin():
            member_result = await session.execute(
                select(Member).where(
                    Member.telegram_id == telegram_id
                )
            )
            member = member_result.scalar_one_or_none()

            if member is None:
                return False, "Member not found."

            earnings_result = await session.execute(
                select(ReferralEarning)
                .join(
                    Referral,
                    ReferralEarning.referral_id == Referral.id,
                )
                .where(
                    Referral.referrer_id == member.id,
                    ReferralEarning.currency == "XTR",
                    ReferralEarning.status == "pending",
                )
                .order_by(ReferralEarning.id)
                .with_for_update()
            )

            earnings = earnings_result.scalars().all()

            total_stars = sum(
                earning.amount for earning in earnings
            )

            if total_stars < MINIMUM_WITHDRAWAL_STARS:
                return (
                    False,
                    "Minimum withdrawal: 500 Stars (R100).\n"
                    f"Your available balance: {total_stars} Stars."
                )

            withdrawal = ReferralWithdrawal(
                member_id=member.id,
                stars_amount=total_stars,
                status="pending",
            )

            session.add(withdrawal)
            await session.flush()

            for earning in earnings:
                earning.status = "reserved"

                session.add(
                    ReferralWithdrawalItem(
                        withdrawal_id=withdrawal.id,
                        earning_id=earning.id,
                    )
                )

        return (
            True,
            "❤️ Withdrawal request submitted!\n\n"
            f"Amount: {total_stars} Stars\n"
            f"Estimated payout: R{total_stars / 5:.2f}\n"
            "Payment method: ZAR\n"
            "Status: Pending admin approval."
        )
