from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties

from app.bot.handlers import router


class BotConfigError(RuntimeError):
    """Falta configuración obligatoria del bot."""


def create_bot(token: str) -> Bot:
    if not token.strip():
        raise BotConfigError("TELEGRAM_BOT_TOKEN no está configurado en .env")
    return Bot(token=token, default=DefaultBotProperties(parse_mode=None))


def create_dispatcher(mini_app_url: str) -> Dispatcher:
    dp = Dispatcher(mini_app_url=mini_app_url)
    dp.include_router(router)
    return dp
