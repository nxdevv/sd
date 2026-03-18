import logging
import aiosqlite
from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from config import ADMIN_ID
from services.user_service import (
    get_all_users, get_user_profile, add_spent,
    get_all_workers, add_worker, remove_worker,
)
from services.order_service import get_active_orders, get_order_logs
from bot.keyboards.admin_kb import admin_main, admin_users_actions, admin_workers_menu, admin_back

logger = logging.getLogger(__name__)
router = Router()


class AdminFSM(StatesGroup):
    topup_amount = State()
    topup_user_id = State()
    paylink_user_id = State()
    paylink_url = State()
    add_worker_id = State()
    remove_worker_id = State()


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


# ─── Entry point ─────────────────────────────────────────────────────────────

@router.message(Command("admin"))
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещён.")
        return
    await message.answer("🛠️ <b>Админ-панель</b>", reply_markup=admin_main(), parse_mode="HTML")


# ─── Menu navigation ─────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:menu")
async def cb_admin_menu(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)
    await callback.message.edit_text("🛠️ <b>Админ-панель</b>", reply_markup=admin_main(), parse_mode="HTML")
    await callback.answer()


# ─── Logs ────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:logs")
async def cb_logs(callback: CallbackQuery, db: aiosqlite.Connection):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    logs = await get_order_logs(db, limit=20)
    if not logs:
        text = "📊 <b>Логи</b>\n\nЗаявок пока нет."
    else:
        lines = ["📊 <b>Последние 20 заявок:</b>\n"]
        status_map = {"pending": "⏳", "accepted": "✅", "cancelled": "❌"}
        for o in logs:
            st = status_map.get(o["status"], "?")
            worker_str = o["worker_name"] or "—"
            lines.append(
                f"{st} <b>#{o['id']}</b> | {o['created_at']}\n"
                f"   👤 {o['client_name']} → 👷 {worker_str}\n"
                f"   📍 {o['location'][:40]}"
            )
        text = "\n".join(lines)

    await callback.message.edit_text(text, reply_markup=admin_back(), parse_mode="HTML")
    await callback.answer()


# ─── Users ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:users")
async def cb_users(callback: CallbackQuery, db: aiosqlite.Connection):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    users = await get_all_users(db)
    if not users:
        text = "👥 <b>Пользователи</b>\n\nПользователей нет."
        await callback.message.edit_text(text, reply_markup=admin_back(), parse_mode="HTML")
    else:
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
        lines = ["👥 <b>Пользователи</b>\n"]
        buttons = []
        for u in users:
            lines.append(
                f"• <b>{u['full_name']}</b> (ID: <code>{u['id']}</code>)\n"
                f"  💰 {u['total_spent']:,.0f} ₸ | Ур. {u['level']} | Скидка {int(u['discount'])}%"
            )
            buttons.append([InlineKeyboardButton(
                text=f"👤 {u['full_name']}",
                callback_data=f"admin:user:{u['id']}"
            )])
        buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="admin:menu")])
        kb = InlineKeyboardMarkup(inline_keyboard=buttons)
        await callback.message.edit_text("\n".join(lines), reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("admin:user:"))
async def cb_user_detail(callback: CallbackQuery, db: aiosqlite.Connection):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    user_id = int(callback.data.split(":")[2])
    profile = await get_user_profile(db, user_id)
    if not profile:
        await callback.answer("Пользователь не найден", show_alert=True)
        return

    text = (
        f"👤 <b>{profile['full_name']}</b>\n"
        f"🆔 ID: <code>{profile['id']}</code>\n"
        f"💰 Потрачено: <b>{profile['total_spent']:,.0f} ₸</b>\n"
        f"🏆 Уровень: {profile['level']} | Скидка: {int(profile['discount'])}%"
    )
    await callback.message.edit_text(text, reply_markup=admin_users_actions(user_id), parse_mode="HTML")
    await callback.answer()


# ─── Top-up balance (FSM) ─────────────────────────────────────────────────

@router.callback_query(F.data.startswith("admin:topup:"))
async def cb_topup_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    user_id = int(callback.data.split(":")[2])
    await state.set_state(AdminFSM.topup_amount)
    await state.update_data(topup_user_id=user_id)
    await callback.message.answer(f"💳 Введите сумму для пополнения пользователю <code>{user_id}</code> (в ₸):", parse_mode="HTML")
    await callback.answer()


@router.message(AdminFSM.topup_amount, F.text)
async def cb_topup_amount(message: Message, state: FSMContext, db: aiosqlite.Connection, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    try:
        amount = float(message.text.replace(",", ".").strip())
        if amount <= 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Введите корректную сумму (число > 0).")
        return

    data = await state.get_data()
    user_id = data["topup_user_id"]
    result = await add_spent(db, user_id, amount)
    await state.clear()

    await message.answer(
        f"✅ Баланс пользователя <code>{user_id}</code> пополнен на <b>{amount:,.0f} ₸</b>\n"
        f"💰 Итого: {result['total_spent']:,.0f} ₸ | Уровень: {result['level']}",
        parse_mode="HTML",
        reply_markup=admin_main(),
    )

    # Notify user
    try:
        await bot.send_message(
            chat_id=user_id,
            text=(
                f"💰 <b>Ваш баланс пополнен!</b>\n\n"
                f"Добавлено: <b>{amount:,.0f} ₸</b>\n"
                f"Итого потрачено: <b>{result['total_spent']:,.0f} ₸</b>\n"
                f"🏆 Уровень: <b>{result['level']}</b> | Скидка: <b>{int(result['discount'])}%</b>"
            ),
            parse_mode="HTML",
        )
    except Exception as e:
        logger.error(f"Failed to notify user {user_id} about topup: {e}")


# ─── Payment link ──────────────────────────────────────────────────────────

@router.callback_query(F.data.startswith("admin:paylink:"))
async def cb_paylink_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    user_id = int(callback.data.split(":")[2])
    await state.set_state(AdminFSM.paylink_url)
    await state.update_data(paylink_user_id=user_id)
    await callback.message.answer(
        f"🔗 Введите ссылку на оплату для пользователя <code>{user_id}</code>:",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminFSM.paylink_url, F.text)
async def cb_paylink_send(message: Message, state: FSMContext, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    data = await state.get_data()
    user_id = data["paylink_user_id"]
    link = message.text.strip()
    await state.clear()

    try:
        await bot.send_message(
            chat_id=user_id,
            text=(
                f"💳 <b>Ссылка на оплату</b>\n\n"
                f"Для оплаты услуги перейдите по ссылке:\n{link}"
            ),
            parse_mode="HTML",
        )
        await message.answer(f"✅ Ссылка отправлена пользователю <code>{user_id}</code>.", parse_mode="HTML")
    except Exception as e:
        await message.answer(f"❌ Не удалось отправить: {e}")


# ─── Workers ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:workers")
async def cb_workers(callback: CallbackQuery, db: aiosqlite.Connection):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    workers = await get_all_workers(db)
    if not workers:
        text = "👷 <b>Работники</b>\n\nРаботников ещё нет."
    else:
        lines = ["👷 <b>Активные работники:</b>\n"]
        for w in workers:
            uname = f"@{w['username']}" if w.get("username") else "—"
            lines.append(f"• <b>{w['full_name']}</b> | {uname} | ID: <code>{w['id']}</code>")
        text = "\n".join(lines)

    await callback.message.edit_text(text, reply_markup=admin_workers_menu(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "admin:worker:add")
async def cb_worker_add_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)
    await state.set_state(AdminFSM.add_worker_id)
    await callback.message.answer(
        "➕ Введите Telegram ID нового работника:\n<i>Попросите его написать @userinfobot</i>",
        parse_mode="HTML",
    )
    await callback.answer()


@router.message(AdminFSM.add_worker_id, F.text)
async def cb_worker_add(message: Message, state: FSMContext, db: aiosqlite.Connection, bot: Bot):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    try:
        worker_id = int(message.text.strip())
    except ValueError:
        await message.answer("❌ Введите числовой ID.")
        return

    try:
        # Try to get user info from Telegram
        chat = await bot.get_chat(worker_id)
        full_name = chat.full_name or str(worker_id)
        username = chat.username
    except Exception:
        full_name = str(worker_id)
        username = None

    await add_worker(db, worker_id, full_name, username)
    await state.clear()

    await message.answer(
        f"✅ Работник <b>{full_name}</b> (<code>{worker_id}</code>) добавлен.",
        parse_mode="HTML",
        reply_markup=admin_main(),
    )
    try:
        await bot.send_message(worker_id, "👷 Вы добавлены как работник (фотограф). Вы будете получать уведомления о новых заявках.")
    except Exception:
        pass


@router.callback_query(F.data == "admin:worker:remove")
async def cb_worker_remove_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)
    await state.set_state(AdminFSM.remove_worker_id)
    await callback.message.answer("➖ Введите Telegram ID работника для удаления:")
    await callback.answer()


@router.message(AdminFSM.remove_worker_id, F.text)
async def cb_worker_remove(message: Message, state: FSMContext, db: aiosqlite.Connection):
    if not is_admin(message.from_user.id):
        await state.clear()
        return

    try:
        worker_id = int(message.text.strip())
    except ValueError:
        await message.answer("❌ Введите числовой ID.")
        return

    await remove_worker(db, worker_id)
    await state.clear()
    await message.answer(
        f"✅ Работник <code>{worker_id}</code> деактивирован.",
        parse_mode="HTML",
        reply_markup=admin_main(),
    )


# ─── Active orders ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin:active")
async def cb_active_orders(callback: CallbackQuery, db: aiosqlite.Connection):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    orders = await get_active_orders(db)
    if not orders:
        text = "📋 <b>Активные заявки</b>\n\nАктивных заявок нет."
    else:
        lines = [f"📋 <b>Активных заявок: {len(orders)}</b>\n"]
        for o in orders:
            uname = f"@{o['client_username']}" if o.get("client_username") else "—"
            lines.append(
                f"🔹 <b>#{o['id']}</b> | {o['created_at']}\n"
                f"   👤 {o['client_name']} ({uname})\n"
                f"   📍 {o['location'][:50]}\n"
                f"   💬 {o['comment'][:50]}"
            )
        text = "\n\n".join(lines)

    await callback.message.edit_text(text, reply_markup=admin_back(), parse_mode="HTML")
    await callback.answer()


# ─── Order Payment Confirmation ──────────────────────────────────────────────

@router.callback_query(F.data.startswith("admin:confirm:"))
async def cb_admin_confirm_payment(callback: CallbackQuery, db: aiosqlite.Connection, bot: Bot):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    parts = callback.data.split(":")
    order_id = int(parts[2])
    client_id = int(parts[3])
    amount = float(parts[4])

    # Add spent amount to user
    result = await add_spent(db, client_id, amount)

    # Mark order as completed
    await db.execute("UPDATE orders SET status = 'completed' WHERE id = ?", (order_id,))
    await db.commit()

    # Update admin message
    await callback.message.edit_text(
        callback.message.text + "\n\n✅ <b>Оплата подтверждена</b>",
        parse_mode="HTML"
    )

    # Notify client
    try:
        await bot.send_message(
            chat_id=client_id,
            text=(
                f"✅ <b>Оплата подтверждена!</b>\n\n"
                f"Спасибо за заказ #{order_id}.\n"
                f"💰 Добавлено к вашей статистике: {amount:,.0f} ₸\n\n"
                f"🏆 Ваш уровень: <b>{result['level']}</b>\n"
                f"🎁 Текущая скидка: <b>{int(result['discount'])}%</b>"
            ),
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Failed to notify client {client_id} about payment confirmation: {e}")

    await callback.answer("Оплата подтверждена, клиент уведомлен.")


@router.callback_query(F.data.startswith("admin:reject:"))
async def cb_admin_reject_payment(callback: CallbackQuery, bot: Bot):
    if not is_admin(callback.from_user.id):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    parts = callback.data.split(":")
    order_id = int(parts[2])
    client_id = int(parts[3])

    # Update admin message
    await callback.message.edit_text(
        callback.message.text + "\n\n❌ <b>Оплата отклонена</b>",
        parse_mode="HTML"
    )

    # Notify client
    try:
        await bot.send_message(
            chat_id=client_id,
            text=(
                f"❌ <b>Оплата заказа #{order_id} отклонена.</b>\n\n"
                f"Пожалуйста, свяжитесь с администратором для уточнения деталей."
            ),
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Failed to notify client {client_id} about payment rejection: {e}")

    await callback.answer("Оплата отклонена.")
