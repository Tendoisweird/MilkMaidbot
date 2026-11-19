from telegram.ext import ContextTypes
from config import CHECK_INTERVAL_SECONDS
from subscription_clock import get_due_reminders, mark_sent
from membership import remove_expired_members


async def check_subscriptions(context: ContextTypes.DEFAULT_TYPE):
    bot = context.bot

    for reminder in get_due_reminders():
        try:
            await bot.send_message(
                chat_id=reminder["user_id"], text=reminder["message"]
            )
            mark_sent(reminder["user_id"], reminder["reminder_day"])
        except Exception as exc:
            print(f"Reminder failed for {reminder['user_id']}: {exc}")

    try:
        results = await remove_expired_members(bot)
        for user_id in results["removed"]:
            try:
                await bot.send_message(
                    chat_id=user_id,
                    text="Your membership has expired and your channel access has been removed. "
                         "Use /start to renew and receive a new invite link."
                )
            except Exception as exc:
                print(f"Expiry notification failed for {user_id}: {exc}")
        for user_id, error in results["failed"]:
            print(f"Could not remove expired member {user_id}: {error}")
    except Exception as exc:
        print(f"Subscription check failed: {exc}")


def setup_scheduler(application):
    if application.job_queue is None:
        raise RuntimeError(
            "JobQueue is unavailable. Install python-telegram-bot[job-queue]."
        )
    application.job_queue.run_repeating(
        check_subscriptions,
        interval=CHECK_INTERVAL_SECONDS,
        first=15,
        name="subscription_checker"
    )
