import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID_RAW = os.getenv("OWNER_ID", "").strip()
CHANNEL_ID = os.getenv("CHANNEL_ID", "").strip()
DB_PATH = os.getenv("DB_PATH", "subscriptions.db")

SUBSCRIPTION_DAYS = 30
STAR_PRICE = 300

# Manual bank-transfer renewal
MANUAL_PRICE = 100
BANK_NAME = "Capitec"
BANK_ACCOUNT_NUMBER = "2519486755"
BANK_ACCOUNT_HOLDER = "SL SHUBE"
PAYMENT_WHATSAPP = "0607773231"

FIRST_REMINDER_DAY = 25
FINAL_REMINDER_DAY = 29
CHECK_INTERVAL_SECONDS = 300


def owner_id() -> int:
    try:
        return int(OWNER_ID_RAW)
    except (TypeError, ValueError):
        raise RuntimeError("OWNER_ID must be your numeric Telegram user ID.")


def channel_id():
    if not CHANNEL_ID:
        raise RuntimeError("CHANNEL_ID is missing.")
    # Telegram accepts either a numeric channel ID or a public @username.
    try:
        return int(CHANNEL_ID)
    except ValueError:
        return CHANNEL_ID


def validate_config():
    missing = []
    if not BOT_TOKEN:
        missing.append("BOT_TOKEN")
    if not OWNER_ID_RAW:
        missing.append("OWNER_ID")
    if not CHANNEL_ID:
        missing.append("CHANNEL_ID")
    if missing:
        raise RuntimeError("Missing environment variables: " + ", ".join(missing))
    owner_id()
    return True
