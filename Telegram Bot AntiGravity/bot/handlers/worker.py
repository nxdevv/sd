import logging
import aiosqlite
from aiogram import Router, F, Bot
from aiogram.types import CallbackQuery, Message

from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from services.order_service import accept_order, cancel_order, get_order
from services.user_service import get_worker
from bot.keyboards.worker_kb import order_ready_actions
from bot.keyboards.user_kb import order_paid_kb
from config import PAYMENT_LINK

logger = logging.getLogger(__name__)
router = Router()


class WorkerOrderFSM(StatesGroup):
    waiting_price = State()
    order_id = State()


@router.callback_query(F.data.startswith("order:accept:"))
async def cb_accept_order(callback: CallbackQuery, db: aiosqlite.Connection, bot: Bot):
    order_id = int(callback.data.split(":")[2])
    worker_id = callback.from_user.id

    success = await accept_order(db, order_id, worker_id)

    if not success:
        await callback.answer("⚠️ Заявка уже принята или недоступна.", show_alert=True)
        return

    order = await get_order(db, order_id)
    worker = await get_worker(db, worker_id)
    worker_name = worker["full_name"] if worker else callback.from_user.full_name
    username_str = f"@{callback.from_user.username}" if callback.from_user.username else worker_name

    # Edit worker's message
    await callback.message.edit_text(
        callback.message.text + f"\n\n✅ <b>Вы приняли эту заявку</b>",
        parse_mode="HTML",
        reply_markup=order_ready_actions(order_id),
    )
    await callback.answer("✅ Заявка принята!")

    # Notify client
    try:
        await bot.send_message(
            chat_id=order["client_id"],
            text=(
                f"🎉 <b>Фотограф найден!</b>\n\n"
                f"Вашу заявку #{order_id} принял фотограф <b>{worker_name}</b> ({username_str}).\n"
                f"Ожидайте — он уже в пути! 🚀"
            ),
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Failed to notify client {order['client_id']}: {e}")


@router.callback_query(F.data.startswith("order:decline:"))
async def cb_decline_order(callback: CallbackQuery, db: aiosqlite.Connection):
    order_id = int(callback.data.split(":")[2])
    worker_id = callback.from_user.id

    success = await cancel_order(db, order_id, worker_id)

    if not success:
        await callback.answer("⚠️ Заявка уже недоступна.", show_alert=True)
        return

    await callback.message.edit_text(
        callback.message.text + "\n\n❌ <b>Вы отклонили эту заявку</b>",
        parse_mode="HTML",
    )
    await callback.answer("Заявка отклонена.")


@router.callback_query(F.data.startswith("order:ready:"))
async def cb_order_ready(callback: CallbackQuery, state: FSMContext):
    order_id = int(callback.data.split(":")[2])
    await state.set_state(WorkerOrderFSM.waiting_price)
    await state.update_data(order_id=order_id)
    await callback.message.answer(f"💰 Введите итоговую стоимость услуги для заказа #{order_id} (в ₸):")
    await callback.answer()


@router.message(WorkerOrderFSM.waiting_price, F.text)
async def process_price(message: Message, state: FSMContext, db: aiosqlite.Connection, bot: Bot):
    try:
        price = float(message.text.replace(",", ".").strip())
        if price <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите корректную сумму числом (например: 5000).")
        return

    data = await state.get_data()
    order_id = data["order_id"]
    await state.clear()

    # Save price to DB
    await db.execute("UPDATE orders SET price = ? WHERE id = ?", (price, order_id))
    await db.commit()

    order = await get_order(db, order_id)
    client_id = order["client_id"]

    # Notify worker
    await message.answer(f"✅ Цена установлена: {price:,.0f} ₸. Клиенту отправлен счет на оплату.")

    # Notify client
    try:
        await bot.send_message(
            chat_id=client_id,
            text=(
                f"📸 <b>Ваше фото готово!</b>\n\n"
                f"Сумма к оплате: <b>{price:,.0f} ₸</b>\n\n"
                f"Пожалуйста, оплатите по ссылке (Kaspi):\n{PAYMENT_LINK}\n\n"
                f"После перевода нажмите кнопку ниже 👇"
            ),
            parse_mode="HTML",
            reply_markup=order_paid_kb(order_id, price),
        )
    except Exception as e:
        logger.error(f"Failed to notify client {client_id} about readiness: {e}")
