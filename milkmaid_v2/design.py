
from telegram import InlineKeyboardButton, InlineKeyboardMarkup


BRAND = "MILK MAID"
DIVIDER = "━━━━━━━━━━━━━━━━━━━━"


def brand_message(section, body=""):
    """Create a consistent monochrome MILK MAID message."""
    heading = (
        f"▪ {BRAND} ▪\n"
        f"{DIVIDER}\n"
        f"{section.upper()}\n"
        f"{DIVIDER}"
    )

    if body:
        return f"{heading}\n\n{body}"

    return heading


def home_keyboard():
    """The original 2x2 MILK MAID homepage."""
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "SUBSCRIPTION",
                callback_data="home:subscription",
            ),
            InlineKeyboardButton(
                "DISPLAY CONTENT",
                callback_data="home:content",
            ),
        ],
        [
            InlineKeyboardButton(
                "REFERRALS & GIFTS",
                callback_data="home:referrals",
            ),
            InlineKeyboardButton(
                "LOCKED PREMIUM VIDEOS",
                callback_data="content:locked",
            ),
        ],
    ])


def back_home_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "⌂ BACK TO HOME",
                callback_data="home:back",
            )
        ]
    ])


def back_content_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "‹ BACK TO CONTENT",
                callback_data="content:back",
            )
        ],
        [
            InlineKeyboardButton(
                "⌂ HOME",
                callback_data="home:back",
            )
        ],
    ])
