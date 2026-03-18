import logging
import aiosqlite
from aiogram import Router, F, Bot
from aiogram.types import Message

from services.user_service import get_user_profile
from bot.keyboards.user_kb import main_menu
from bot.keyboards.admin_kb import admin_confirm_payment_kb
from config import ADMIN_ID
from aiogram.types import CallbackQuery

logger = logging.getLogger(__name__)
router = Router()

INFO_TEXT = (
    "ℹ️ <b>О сервисе</b>\n\n"
    "📸 Мы быстро найдем фотографа\n"
    "🏆 Накапливайте покупки и получайте скидки:\n\n"
    "  • До 5 000 ₸ → Уровень 1 (0%)\n"
    "  • 5 000–10 000 ₸ → Уровень 2 (5%)\n"
    "  • 10 000–20 000 ₸ → Уровень 3 (10%)\n"
    "  • 20 000–50 000 ₸ → Уровень 4 (15%)\n"
    "  • 50 000+ ₸ → Уровень 5 (20%)\n\n"
    "💳 Оплата через Kaspi."
)


@router.message(F.text == "👤 Мой профиль")
async def profile_handler(message: Message, db: aiosqlite.Connection):
    profile = await get_user_profile(db, message.from_user.id)

    if not profile:
        await message.answer("❌ Профиль не найден. Нажмите /start.")
        return

    stars = "⭐" * profile["level"]
    await message.answer(
        f"👤 <b>Мой профиль</b>\n\n"
        f"👤 Имя: <b>{profile['full_name']}</b>\n"
        f"💰 Потрачено: <b>{profile['total_spent']:,.0f} ₸</b>\n"
        f"🏆 Уровень: <b>{profile['level']}</b> {stars}\n"
        f"🎁 Скидка: <b>{int(profile['discount'])}%</b>",
        reply_markup=main_menu(),
        parse_mode="HTML",
    )


@router.message(F.text == "ℹ️ Информация")
async def info_handler(message: Message):
    await message.answer(INFO_TEXT, parse_mode="HTML", reply_markup=main_menu())


@router.callback_query(F.data.startswith("order:paid:"))
async def cb_order_paid(callback: CallbackQuery, bot: Bot):
    parts = callback.data.split(":")
    order_id = int(parts[2])
    amount = float(parts[3])
    client_id = callback.from_user.id
    client_name = callback.from_user.full_name
    client_username = f"@{callback.from_user.username}" if callback.from_user.username else "—"

    # Notify admin
    try:
        await bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                f"💳 <b>Оплата заказа #{order_id}</b>\n\n"
                f"👤 Клиент: {client_name} ({client_username})\n"
                f"💰 Заявленная сумма: <b>{amount:,.0f} ₸</b>\n\n"
                f"Пожалуйста, проверьте поступление средств и подтвердите."
            ),
            parse_mode="HTML",
            reply_markup=admin_confirm_payment_kb(order_id, client_id, amount),
        )
        await callback.message.edit_text(
            callback.message.text + "\n\n⏳ <i>Уведомление отправлено. Ожидайте подтверждения оплаты...</i>",
            parse_mode="HTML"
        )
        await callback.answer("Уведомление об оплате отправлено!")
    except Exception as e:
        logger.error(f"Failed to notify admin about payment for order {order_id}: {e}")
        await callback.answer("Ошибка при отправке уведомления.", show_alert=True)
