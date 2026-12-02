
from telegram import Update
from telegram.ext import ContextTypes

from withdrawal_service import request_withdrawal


async def withdraw_handler(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    user = update.effective_user

    success, message = await request_withdrawal(user.id)

    await update.effective_message.reply_text(message)


