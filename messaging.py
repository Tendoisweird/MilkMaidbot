"""
messaging.py

Message templates for the Telegram Subscription Bot.

Imported by main.py as:
    from messaging import welcome_text, subscription_text
"""

from datetime import datetime, date, timezone

from config import STAR_PRICE, MANUAL_PRICE, SUBSCRIPTION_DAYS

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _format_expiry(value):
    """
    Format a membership expiry value as a readable date string.

    Accepts a datetime, a date, a Unix timestamp (int/float), or an
    ISO-8601 / common date string. Returns "N/A" if the value is empty
    or cannot be parsed.
    """
    if value is None or value == "":
        return "N/A"

    try:
        if isinstance(value, datetime):
            return value.strftime("%d %B %Y")

        if isinstance(value, date):
            return value.strftime("%d %B %Y")

        if isinstance(value, (int, float)):
            return datetime.fromtimestamp(value, tz=timezone.utc).strftime("%d %B %Y")

        if isinstance(value, str):
            text = value.strip()
            if not text:
                return "N/A"

            # ISO-8601 (handles "2026-12-19", "2026-12-19T10:00:00", etc.)
            try:
                return datetime.fromisoformat(text.replace("Z", "+00:00")).strftime("%d %B %Y")
            except ValueError:
                pass

            # Other common formats
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y"):
                try:
                    return datetime.strptime(text, fmt).strftime("%d %B %Y")
                except ValueError:
                    continue

            # Numeric string timestamp
            try:
                return datetime.fromtimestamp(float(text), tz=timezone.utc).strftime("%d %B %Y")
            except ValueError:
                return text
    except (OverflowError, OSError, ValueError, TypeError):
        pass

    return "N/A"


def _get_field(subscriber, *names):
    """Read a field from a dict, object, or sqlite Row-style subscriber."""
    if subscriber is None:
        return None

    for name in names:
        if isinstance(subscriber, dict):
            if name in subscriber and subscriber[name] not in (None, ""):
                return subscriber[name]
        else:
            try:
                value = getattr(subscriber, name, None)
                if value not in (None, ""):
                    return value
            except Exception:
                pass
            try:
                value = subscriber[name]
                if value not in (None, ""):
                    return value
            except Exception:
                pass
    return None


def _is_active(expiry_value):
    """Return True if the expiry value is in the future."""
    if expiry_value is None or expiry_value == "":
        return False

    try:
        if isinstance(expiry_value, datetime):
            dt = expiry_value
        elif isinstance(expiry_value, date):
            dt = datetime(expiry_value.year, expiry_value.month, expiry_value.day)
        elif isinstance(expiry_value, (int, float)):
            dt = datetime.fromtimestamp(expiry_value, tz=timezone.utc)
        else:
            text = str(expiry_value).strip()
            try:
                dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
            except ValueError:
                dt = None
                for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y"):
                    try:
                        dt = datetime.strptime(text, fmt)
                        break
                    except ValueError:
                        continue
                if dt is None:
                    dt = datetime.fromtimestamp(float(text), tz=timezone.utc)

        if dt.tzinfo is None:
            return dt > datetime.now()
        return dt > datetime.now(timezone.utc)
    except Exception:
        return False


def _payment_options():
    """Shared block describing both payment options."""
    return (
        "💳 Payment options:\n\n"
        f"⭐ Telegram Stars: {STAR_PRICE} Stars\n"
        f"🏦 Manual bank payment: R{MANUAL_PRICE}\n\n"
        f"Each payment gives you {SUBSCRIPTION_DAYS} days of membership."
    )


# ---------------------------------------------------------------------------
# Public message functions
# ---------------------------------------------------------------------------
def welcome_text():
    """Welcome message that shows both payment options."""
    return (
        "👋 Welcome!\n\n"
        "Thanks for stopping by. Subscribe to unlock your "
        f"{SUBSCRIPTION_DAYS}-day membership.\n\n"
        f"{_payment_options()}\n\n"
        "Choose a payment option below to get started."
    )


def subscription_text(subscriber):
    """Show a member's current membership status and expiry date."""
    expiry = _get_field(subscriber, "expiry", "expires_at", "expiry_date", "expires")

    if expiry is None:
        return (
            "📋 Membership status: Not subscribed\n\n"
            "You don't have an active membership yet.\n\n"
            f"{_payment_options()}"
        )

    expiry_str = _format_expiry(expiry)

    if _is_active(expiry):
        return (
            "✅ Membership status: Active\n"
            f"📅 Expires on: {expiry_str}\n\n"
            "Thanks for being a member! You'll get a reminder before "
            "your membership ends."
        )

    return (
        "⚠️ Membership status: Expired\n"
        f"📅 Expired on: {expiry_str}\n\n"
        "Renew now to get your access back.\n\n"
        f"{_payment_options()}"
    )


def expired_text():
    """Message sent when a membership has expired."""
    return (
        "⚠️ Your membership has expired.\n\n"
        "Renew now to regain access:\n\n"
        f"⭐ Telegram Stars: {STAR_PRICE} Stars\n"
        f"🏦 Manual bank payment: R{MANUAL_PRICE}\n\n"
        f"Each renewal adds {SUBSCRIPTION_DAYS} days of membership."
    )


def reminder_text(day=None, days_left=None):
    """
    Generate a renewal reminder.

    Either argument may be used to say how long is left:
      - days_left: number of days remaining
      - day: alias for days_left (e.g. 7, 3, 1)
    """
    remaining = days_left if days_left is not None else day

    try:
        remaining = int(remaining) if remaining is not None else None
    except (TypeError, ValueError):
        remaining = None

    if remaining is None:
        headline = "⏰ Your membership is expiring soon."
    elif remaining <= 0:
        headline = "⏰ Your membership expires today."
    elif remaining == 1:
        headline = "⏰ Your membership expires in 1 day."
    else:
        headline = f"⏰ Your membership expires in {remaining} days."

    return (
        f"{headline}\n\n"
        "Renew now to keep your access without interruption:\n\n"
        f"⭐ Telegram Stars: {STAR_PRICE} Stars\n"
        f"🏦 Manual bank payment: R{MANUAL_PRICE}\n\n"
        f"Each renewal adds {SUBSCRIPTION_DAYS} days of membership."
    )
