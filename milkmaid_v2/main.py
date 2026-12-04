
import logging

from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    PreCheckoutQueryHandler,
    PaidMediaPurchasedHandler,
    filters,
)

from config import settings
from database import init_database, close_database

from home_handlers import start_handler, menu_callback
from content_handlers import content_home_handler, content_callback
from content_admin import content_upload_conversation
from gift_handlers import gift_conversation_handler
from tip_handlers import tip_conversation_handler
from preview_reactions import preview_reaction_callback

from payment_handlers import (
    precheckout_handler,
    successful_payment_handler,
    paid_media_purchased_handler,
)

from expiry_job import check_expired_members
from reminder_service import send_subscription_reminders

from referral_service import (
    award_previous_month_referral_bonus,
    recover_missing_referral_commissions,
)

from admin_handlers import admin_handler

from member_admin import (
    subscribers_handler,
    stats_handler,
    member_handler,
)

from payment_admin import (
    payments_handler,
    revenue_handler,
)

from referral_handlers import (
    referral_handler,
    referral_help_callback,
)

from withdrawal_handlers import (
    withdraw_handler,
    referral_withdraw_callback,
)

from withdrawal_admin import (
    withdrawals_handler,
    approve_withdrawal_handler,
    reject_withdrawal_handler,
    paid_withdrawal_handler,
)


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)


async def post_init(application):
    await init_database()

    application.job_queue.run_repeating(
        check_expired_members,
        interval=3600,
        first=10,
        name="subscription-expiry-check",
    )

    application.job_queue.run_repeating(
        reminder_job,
        interval=3600,
        first=30,
        name="subscription-reminders",
    )

    application.job_queue.run_repeating(
        monthly_referral_job,
        interval=86400,
        first=60,
        name="monthly-referral-reward",
    )

    application.job_queue.run_repeating(
        referral_commission_recovery_job,
        interval=300,
        first=90,
        name="referral-commission-recovery",
    )

    logger.info("Database initialized successfully")
    logger.info("Background jobs scheduled")


async def reminder_job(context):
    await send_subscription_reminders(context.bot)


async def monthly_referral_job(context):
    try:
        awarded = await award_previous_month_referral_bonus()

        if awarded:
            logger.info(
                "Monthly referral reward processed successfully."
            )

    except Exception:
        logger.exception(
            "Monthly referral reward job failed."
        )


async def referral_commission_recovery_job(context):
    try:
        await recover_missing_referral_commissions()

    except Exception:
        logger.exception(
            "Referral commission recovery job failed."
        )


async def post_shutdown(application):
    await close_database()
    logger.info("Database connection closed")


def main():
    application = (
        Application.builder()
        .token(settings.BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .build()
    )

    # Admin content upload conversation
    application.add_handler(content_upload_conversation())

    # Gift subscription conversation
    application.add_handler(gift_conversation_handler())

    # Voluntary Stars tip conversation
    application.add_handler(tip_conversation_handler())

    # Member commands
    application.add_handler(CommandHandler("start", start_handler))
    application.add_handler(CommandHandler("content", content_home_handler))
    application.add_handler(CommandHandler("referral", referral_handler))
    application.add_handler(CommandHandler("withdraw", withdraw_handler))

    # Admin commands
    application.add_handler(CommandHandler("admin", admin_handler))
    application.add_handler(CommandHandler("subscribers", subscribers_handler))
    application.add_handler(CommandHandler("stats", stats_handler))
    application.add_handler(CommandHandler("member", member_handler))
    application.add_handler(CommandHandler("payments", payments_handler))
    application.add_handler(CommandHandler("revenue", revenue_handler))

    # Admin withdrawal actions
    application.add_handler(
        CommandHandler("withdrawals", withdrawals_handler)
    )
    application.add_handler(
        CommandHandler("approve_withdrawal", approve_withdrawal_handler)
    )
    application.add_handler(
        CommandHandler("reject_withdrawal", reject_withdrawal_handler)
    )
    application.add_handler(
        CommandHandler("paid_withdrawal", paid_withdrawal_handler)
    )

    # Public preview reactions
    application.add_handler(
        CallbackQueryHandler(
            preview_reaction_callback,
            pattern=r"^previewreact:",
        )
    )

    # Content and referral buttons
    application.add_handler(
        CallbackQueryHandler(content_callback, pattern=r"^content:")
    )

    application.add_handler(
        CallbackQueryHandler(
            referral_withdraw_callback,
            pattern=r"^referral:withdraw$",
        )
    )

    application.add_handler(
        CallbackQueryHandler(
            referral_help_callback,
            pattern=r"^referral:help$",
        )
    )

    # Homepage and remaining menu callbacks
    application.add_handler(CallbackQueryHandler(menu_callback))

    # Ordinary invoice payments
    application.add_handler(
        PreCheckoutQueryHandler(precheckout_handler)
    )

    application.add_handler(
        MessageHandler(
            filters.SUCCESSFUL_PAYMENT,
            successful_payment_handler,
        )
    )

    # Native Telegram paid-media purchases (photos and videos)
    application.add_handler(
        PaidMediaPurchasedHandler(paid_media_purchased_handler)
    )

    logger.info("MILK MAID bot is starting")
    application.run_polling()


if __name__ == "__main__":
    main()
