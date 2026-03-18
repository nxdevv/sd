import logging
import aiosqlite
from aiogram import Router, F, Bot
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from services.user_service import get_or_create_user, get_all_workers
from services.order_service import create_order
from bot.keyboards.user_kb import main_menu, location_keyboard, cancel_keyboard, remove_keyboard
from bot.keyboards.worker_kb import order_actions
from config import ADMIN_ID

logger = logging.getLogger(__name__)
router = Router()


class OrderFSM(StatesGroup):
    waiting_location = State()
    waiting_comment = State()


@router.message(F.text == "📸 Вызвать фотографа")
async def start_order(message: Message, state: FSMContext, db: aiosqlite.Connection):
    # Register user if not yet exists
    user = message.from_user
    await get_or_create_user(db, user.id, user.username, user.full_name)

    await state.set_state(OrderFSM.waiting_location)
    await message.answer(
        "📍 <b>Шаг 1/2</b>\n\nВведите где вы находитесь. (Батут , Сцена , Песочница):",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(OrderFSM.waiting_location, F.text == "❌ Отмена")
@router.message(OrderFSM.waiting_comment, F.text == "❌ Отмена")
async def cancel_order_fsm(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Вызов отменён.", reply_markup=main_menu())


@router.message(OrderFSM.waiting_location, F.text)
async def got_text_location(message: Message, state: FSMContext):
    if message.text in ("❌ Отмена", "📸 Вызвать фотографа"):
        return
    await state.update_data(location=message.text)
    await state.set_state(OrderFSM.waiting_comment)
    await message.answer(
        "📝 <b>Шаг 2/2</b>\n\nНапишите комментарий к заказу\n"
        "<i>Например: «2 ребёнка, срочно»</i>",
        reply_markup=cancel_keyboard(),
        parse_mode="HTML",
    )


@router.message(OrderFSM.waiting_comment, F.text)
async def got_comment(message: Message, state: FSMContext, db: aiosqlite.Connection, bot: Bot):
    if message.text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Вызов отменён.", reply_markup=main_menu())
        return

    data = await state.get_data()
    location = data.get("location", "Не указана")
    comment = message.text

    # Create order in DB
    order_id = await create_order(db, message.from_user.id, location, comment)

    await state.clear()
    await message.answer(
        f"✅ <b>Заявка #{order_id} создана!</b>\n\n"
        "Ожидайте 📸",
        reply_markup=main_menu(),
        parse_mode="HTML",
    )

    # Notify all workers
    workers = await get_all_workers(db)
    if not workers:
        logger.warning("No active workers to notify for order #%s", order_id)
        return

    user = message.from_user
    username_str = f"@{user.username}" if user.username else "нет username"
    order_text = (
        f"🔔 <b>Новая заявка #{order_id}</b>\n\n"
        f"👤 Клиент: <b>{user.full_name}</b> ({username_str})\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"📍 Локация: {location}\n"
        f"💬 Комментарий: {comment}\n"
        f"🕐 Время: {__import__('datetime').datetime.now().strftime('%d.%m.%Y %H:%M')}"
    )

    for worker in workers:
        try:
            await bot.send_message(
                chat_id=worker["id"],
                text=order_text,
                reply_markup=order_actions(order_id),
                parse_mode="HTML",
            )
        except Exception as e:
            logger.error(f"Failed to notify worker {worker['id']}: {e}")

    # Notify admin
    try:
        await bot.send_message(
            chat_id=ADMIN_ID,
            text=f"👑 [АДМИН] {order_text}",
            reply_markup=order_actions(order_id),
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Failed to notify admin {ADMIN_ID}: {e}")
