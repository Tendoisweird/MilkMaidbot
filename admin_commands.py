from telegram import Update
from telegram.ext import ContextTypes
from config import owner_id, channel_id, SUBSCRIPTION_DAYS
from admin import dashboard, get_all_subscribers, get_pending_payments
from renewal import owner_approves_payment, owner_rejects_payment


def is_owner(user_id):
    return int(user_id) == owner_id()


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        return
    await update.message.reply_text(
        "Admin commands:\\n/stats\\n/subscribers\\n/pending\\n/approve USER_ID\\n/reject USER_ID"
    )


async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        return
    data = dashboard()
    await update.message.reply_text(
        f"Subscribers: {data['total']}\\nActive: {data['active']}\\n"
        f"Expired: {data['expired']}\\nPending manual renewals: {data['pending']}"
    )


async def subscribers_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        return
    rows = get_all_subscribers()
    if not rows:
        await update.message.reply_text("No subscribers yet.")
        return
    lines = []
    for row in rows[:50]:
        label = row.get("username") or row.get("first_name") or "No name"
        lines.append(
            f"{label} | ID: {row['user_id']} | {row['status']} | expires: {row['expires_at']}"
        )
    await update.message.reply_text("\\n".join(lines))


async def pending_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        return
    rows = get_pending_payments()
    if not rows:
        await update.message.reply_text("No pending manual renewal requests.")
        return
    lines = [
        f"{r.get('first_name') or r.get('username') or 'Member'} | "
        f"Telegram ID: {r['user_id']}"
        for r in rows
    ]
    await update.message.reply_text(
        "Pending manual renewal requests:\\n" + "\\n".join(lines) +
        "\\n\\nVerify the R100 deposit before approving.\\n"
        "Approve with /approve USER_ID or reject with /reject USER_ID."
    )


async def approve_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        return
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Use: /approve USER_ID")
        return

    user_id = int(context.args[0])

    # Check that this member really has a pending manual renewal before
    # creating a Telegram invite link.
    pending_rows = get_pending_payments()
    has_pending_request = any(
        int(row.get("user_id", -1)) == user_id for row in pending_rows
    )
    if not has_pending_request:
        await update.message.reply_text(
            "No pending manual renewal found for that ID. No invite link was created."
        )
        return

    # Create the invite before approving so a Telegram invite error does not
    # activate a renewal that cannot be delivered to the member.
    try:
        invite = await context.bot.create_chat_invite_link(
            chat_id=channel_id(),
            member_limit=1,
            name=f"Renewal-{user_id}"
        )
    except Exception as exc:
        await update.message.reply_text(
            f"Could not create an invite link. The renewal was NOT approved. Error: {exc}"
        )
        return

    # Re-check/approve in the database after link creation. If another action
    # changed the request in the meantime, revoke the unused invite if possible.
    if not owner_approves_payment(user_id):
        try:
            await context.bot.revoke_chat_invite_link(
                chat_id=channel_id(),
                invite_link=invite.invite_link
            )
        except Exception:
            pass
        await update.message.reply_text(
            "The pending request changed before approval. The renewal was not approved, "
            "and the unused invite link was revoked if Telegram allowed it."
        )
        return

    try:
        await context.bot.send_message(
            user_id,
            f"Your manual renewal has been approved for {SUBSCRIPTION_DAYS} days.\\n"
            f"Join or rejoin the private channel here: {invite.invite_link}"
        )
        await update.message.reply_text(
            f"Approved. The {SUBSCRIPTION_DAYS}-day renewal link was sent to {user_id}."
        )
    except Exception as exc:
        await update.message.reply_text(
            f"Renewal approved, but Telegram could not deliver the invite to {user_id}.\\n"
            f"Send this link to the member manually: {invite.invite_link}\\n"
            f"Delivery error: {exc}"
        )


async def reject_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        return
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text("Use: /reject USER_ID")
        return

    user_id = int(context.args[0])
    if not owner_rejects_payment(user_id):
        await update.message.reply_text("No pending manual renewal found for that ID.")
        return

    try:
        await context.bot.send_message(
            user_id,
            "Your manual renewal request was not approved. Please contact the channel owner."
        )
    except Exception:
        pass

    await update.message.reply_text(f"Rejected request for {user_id}.")
