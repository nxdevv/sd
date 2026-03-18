import logging
import aiosqlite
from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message

from services.user_service import get_or_create_user
from bot.keyboards.user_kb import main_menu

logger = logging.getLogger(__name__)
router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message, db: aiosqlite.Connection):
    user = message.from_user
    await get_or_create_user(
        db,
        user_id=user.id,
        username=user.username,
        full_name=user.full_name,
    )

    await message.answer(
        f"👋 Привет, <b>{user.first_name}</b>!\n\n"
        "Я помогу вам вызвать фотографа быстро и удобно.\n"
        "Выберите действие:",
        reply_markup=main_menu(),
        parse_mode="HTML",
    )
    logger.info(f"User {user.id} started the bot")
