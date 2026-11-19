from database import due_reminders, mark_reminder_sent, expired_subscribers, mark_expired


def get_due_reminders():
    return [
        {
            "user_id": user_id,
            "reminder_day": day,
            "message": (
                "Your membership expires in about 5 days. Renew now to keep access."
                if day == 25 else
                "Your membership expires in about 1 day. Please renew to avoid losing access."
            )
        }
        for user_id, day in due_reminders()
    ]


def mark_sent(user_id, reminder_day):
    mark_reminder_sent(user_id, reminder_day)


def get_expired_members():
    return expired_subscribers()


def mark_member_expired(user_id):
    mark_expired(user_id)
