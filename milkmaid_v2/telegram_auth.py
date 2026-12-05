
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from config import settings


def validate_telegram_init_data(
    init_data: str,
    max_age_seconds: int = 86400,
) -> dict:
    """
    Verify Telegram Mini App initData using the bot token.
    Returns the verified Telegram user data.
    Raises ValueError if validation fails.
    """

    if not init_data:
        raise ValueError("Missing Telegram initData")

    try:
        pairs = parse_qsl(
            init_data,
            keep_blank_values=True,
            strict_parsing=True,
        )
    except ValueError as exc:
        raise ValueError("Invalid initData format") from exc

    data = dict(pairs)

    if len(data) != len(pairs):
        raise ValueError("Duplicate initData fields")

    received_hash = data.pop("hash", None)
    if not received_hash:
        raise ValueError("Missing Telegram hash")

    auth_date = data.get("auth_date")
    if not auth_date:
        raise ValueError("Missing authentication date")

    try:
        auth_timestamp = int(auth_date)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid authentication date") from exc

    now = int(time.time())

    if auth_timestamp > now + 60:
        raise ValueError("Authentication date is in the future")

    if now - auth_timestamp > max_age_seconds:
        raise ValueError("Telegram authentication has expired")

    data_check_string = "\n".join(
        f"{key}={value}"
        for key, value in sorted(data.items())
    )

    secret_key = hmac.new(
        b"WebAppData",
        settings.BOT_TOKEN.encode(),
        hashlib.sha256,
    ).digest()

    calculated_hash = hmac.new(
        secret_key,
        data_check_string.encode(),
        hashlib.sha256,
    ).hexdigest()

    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Telegram authentication failed")

    user_data = data.get("user")
    if not user_data:
        raise ValueError("Missing Telegram user")

    try:
        user = json.loads(user_data)
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid Telegram user data") from exc

    if not isinstance(user, dict) or not user.get("id"):
        raise ValueError("Invalid Telegram user")

    return user
