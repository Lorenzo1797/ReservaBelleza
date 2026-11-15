import asyncio
import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

from app.bot import data
from app.bot.keyboards import HELP_CALLBACK, is_valid_mini_app_url, main_menu

router = Router(name="basic")
logger = logging.getLogger("reservabelleza.bot")

WELCOME = (
    "Bienvenido a ReservaBelleza ✨\n"
    "Reserva tus servicios de belleza y bienestar de forma sencilla."
)
MINI_APP_PENDING = "La Mini App aún no está disponible. Intenta de nuevo más tarde."
HELP_TEXT = (
    "Comandos disponibles:\n"
    "/start — inicio y acceso a la Mini App\n"
    "/reservar — solicitar una cita\n"
    "/mis_citas — ver tus próximas citas\n"
    "/help o /ayuda — esta ayuda\n\n"
    "Toca «Abrir ReservaBelleza» para consultar servicios y solicitar una cita."
)


async def _remember(message: Message) -> None:
    """Quien escribe al bot permite que podamos enviarle avisos; se registra para las notificaciones."""
    user = getattr(message, "from_user", None)
    user_id = getattr(user, "id", None)
    if not isinstance(user_id, int):
        return
    name = str(getattr(user, "full_name", "") or user_id)[:160]
    try:
        await asyncio.to_thread(data.mark_bot_started, user_id, name)
    except Exception as exc:  # noqa: BLE001 - el bot sigue respondiendo aunque falle el registro
        logger.warning("No se pudo registrar el inicio del bot: %s", type(exc).__name__)


@router.message(CommandStart())
async def cmd_start(message: Message, mini_app_url: str = "") -> None:
    await _remember(message)
    text = WELCOME if is_valid_mini_app_url(mini_app_url) else f"{WELCOME}\n\n{MINI_APP_PENDING}"
    await message.answer(text, reply_markup=main_menu(mini_app_url))


@router.message(Command("reservar"))
async def cmd_reservar(message: Message, mini_app_url: str = "") -> None:
    await _remember(message)
    if is_valid_mini_app_url(mini_app_url):
        text = "Toca el botón para elegir servicio, fecha y hora."
    else:
        text = MINI_APP_PENDING
    await message.answer(text, reply_markup=main_menu(mini_app_url))


@router.message(Command("mis_citas"))
async def cmd_mis_citas(message: Message, mini_app_url: str = "") -> None:
    await _remember(message)
    user_id = getattr(getattr(message, "from_user", None), "id", None)
    lines: list[str] = []
    if isinstance(user_id, int):
        try:
            lines = await asyncio.to_thread(data.upcoming_lines, user_id)
        except Exception as exc:  # noqa: BLE001
            logger.warning("No se pudieron consultar las citas: %s", type(exc).__name__)
    if lines:
        text = "Tus próximas citas:\n" + "\n".join(lines)
        if is_valid_mini_app_url(mini_app_url):
            text += "\n\nPuedes ver el detalle en la Mini App."
    elif is_valid_mini_app_url(mini_app_url):
        text = "No tienes citas próximas. Usa /reservar para solicitar una."
    else:
        text = f"No encontramos citas próximas.\n\n{MINI_APP_PENDING}"
    await message.answer(text, reply_markup=main_menu(mini_app_url))


@router.message(Command("help", "ayuda"))
async def cmd_help(message: Message, mini_app_url: str = "") -> None:
    await _remember(message)
    await message.answer(HELP_TEXT, reply_markup=main_menu(mini_app_url))


@router.callback_query(F.data == HELP_CALLBACK)
async def on_help_button(callback: CallbackQuery) -> None:
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.answer(HELP_TEXT)
