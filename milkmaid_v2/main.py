
import logging

from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    MessageHandler,
    PreCheckoutQueryHandler,
    filters,
)

from config import settings
from database import init_database, close_database
from home_handlers import start_handler, menu_callback
from payment_handlers import (
    precheckout_handler,
    successful_payment_handler,
)


logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)


async def post_init(application):
    await init_database()
    logger.info("Database initialized successfully")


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

    application.add_handler(
        CommandHandler("start", start_handler)
    )

    application.add_handler(
        CallbackQueryHandler(menu_callback)
    )

    application.add_handler(
        PreCheckoutQueryHandler(precheckout_handler)
    )

    application.add_handler(
        MessageHandler(
            filters.SUCCESSFUL_PAYMENT,
            successful_payment_handler,
        )
    )

    logger.info("MILK MAID bot is starting")

    application.run_polling()


if __name__ == "__main__":
    main()
