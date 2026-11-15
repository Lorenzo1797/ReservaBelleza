from unittest.mock import AsyncMock, MagicMock

import pytest
from aiogram.types import Message

from app.bot import handlers
from app.bot.factory import BotConfigError, create_bot, create_dispatcher
from app.bot.keyboards import main_menu

URL = "https://example.test/app"


def _message():
    m = MagicMock(spec=Message)
    m.answer = AsyncMock()
    return m


def _buttons(markup):
    return [b for row in markup.inline_keyboard for b in row]


async def test_start_with_https_url_offers_mini_app_button():
    m = _message()
    await handlers.cmd_start(m, mini_app_url=URL)
    markup = m.answer.await_args.kwargs["reply_markup"]
    assert any(b.web_app and b.web_app.url == URL for b in _buttons(markup))
    assert "no está disponible" not in m.answer.await_args.args[0]


async def test_start_without_url_does_not_invent_one():
    m = _message()
    await handlers.cmd_start(m, mini_app_url="")
    markup = m.answer.await_args.kwargs["reply_markup"]
    assert not any(b.web_app for b in _buttons(markup))
    assert "no está disponible" in m.answer.await_args.args[0]


async def test_http_url_is_rejected_for_button():
    assert not any(b.web_app for b in _buttons(main_menu("http://insecure.test")))


async def test_help_lists_commands():
    m = _message()
    await handlers.cmd_help(m, mini_app_url=URL)
    text = m.answer.await_args.args[0]
    assert "/start" in text and "/help" in text and "/ayuda" in text


async def test_dispatcher_routes_start_help_and_ayuda_alias():
    from aiogram.filters import Command

    dp = create_dispatcher(URL)
    assert dp.sub_routers
    filters = [
        f.callback
        for h in handlers.router.message.handlers
        for f in h.filters
    ]
    commands = {c for f in filters if isinstance(f, Command) for c in f.commands}
    assert {"help", "ayuda"} <= commands


def test_create_bot_requires_token():
    with pytest.raises(BotConfigError):
        create_bot("  ")


def test_create_bot_with_valid_format_token_does_not_call_network():
    assert create_bot("123456:TEST-ONLY-NOT-A-REAL-TOKEN").token.startswith("123456")
