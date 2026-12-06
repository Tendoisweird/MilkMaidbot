from telegram import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

BRAND = "MILK MAID"
DIVIDER = "━━━━━━━━━━━━━━━━━━━━"

MINI_APP_URL = (
    "https://wholesome-reprieve-production-b85feb26.up.railway.app"
    "/webapp/index.html"
)


def brand_message(section, body=""):
    heading = (
        f"▪ {BRAND} ▪\n"
        f"{DIVIDER}\n"
        f"{section.upper()}\n"
        f"{DIVIDER}"
    )
    return f"{heading}\n\n{body}" if body else heading


def home_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✦ OPEN MILK MAID MEMBER SPACE ✦",
                web_app=WebAppInfo(url=MINI_APP_URL),
            )
        ],
        [
            InlineKeyboardButton("SUBSCRIPTION", callback_data="home:subscription"),
            InlineKeyboardButton("REFERRALS & GIFTS", callback_data="home:referrals"),
        ],
        [
            InlineKeyboardButton("DISPLAY CONTENT", callback_data="home:content"),
            InlineKeyboardButton("PRIVATE MEDIA", callback_data="content:locked"),
        ],
    ])


def back_home_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⌂ BACK TO HOME", callback_data="home:back")]
    ])


def back_content_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("‹ BACK TO CONTENT", callback_data="content:back")],
        [InlineKeyboardButton("⌂ HOME", callback_data="home:back")],
    ])
