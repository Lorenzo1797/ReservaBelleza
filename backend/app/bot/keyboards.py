from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

HELP_CALLBACK = "menu:help"


def is_valid_mini_app_url(url: str) -> bool:
    return url.startswith("https://") and len(url) > len("https://")


def main_menu(mini_app_url: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    if is_valid_mini_app_url(mini_app_url):
        rows.append(
            [InlineKeyboardButton(text="Abrir ReservaBelleza", web_app=WebAppInfo(url=mini_app_url))]
        )
    rows.append([InlineKeyboardButton(text="Ayuda", callback_data=HELP_CALLBACK)])
    return InlineKeyboardMarkup(inline_keyboard=rows)
