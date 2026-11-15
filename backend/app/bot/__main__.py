"""Ejecuta el bot con long polling: `python -m app.bot`."""

import asyncio
import logging
import sys

from app.bot.factory import BotConfigError, create_bot, create_dispatcher
from app.bot.instance_lock import acquire_bot_lock, release_bot_lock
from app.config import get_settings
from app.database import _session_factory, get_engine
from app.services.notification_dispatcher import run_loop


async def run() -> None:
    settings = get_settings()
    bot = create_bot(settings.telegram_bot_token)
    dp = create_dispatcher(settings.mini_app_url)
    worker = None
    try:
        me = await bot.get_me()
        logging.info("Bot iniciado como @%s", me.username)
        if settings.notifications_enabled:
            async def send(chat_id: int, text: str) -> None:
                await bot.send_message(chat_id, text)

            worker = asyncio.create_task(run_loop(_session_factory(), send, settings))
            logging.info("Envío de notificaciones y recordatorios activo")
        await dp.start_polling(bot)
    finally:
        if worker:
            worker.cancel()
        await bot.session.close()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    lock = acquire_bot_lock(get_engine())
    if lock is None:
        print("Ya hay otra instancia del bot en ejecución; esta se cierra.", file=sys.stderr)
        raise SystemExit(1)
    try:
        asyncio.run(run())
    except BotConfigError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    finally:
        release_bot_lock(lock)


if __name__ == "__main__":
    main()
