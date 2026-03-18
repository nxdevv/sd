from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def admin_main() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📊 Логи заявок", callback_data="admin:logs")],
            [InlineKeyboardButton(text="👥 Пользователи", callback_data="admin:users")],
            [InlineKeyboardButton(text="👷 Работники", callback_data="admin:workers")],
            [InlineKeyboardButton(text="📋 Активные заявки", callback_data="admin:active")],
        ]
    )


def admin_users_actions(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💳 Пополнить баланс", callback_data=f"admin:topup:{user_id}")],
            [InlineKeyboardButton(text="🔗 Отправить ссылку на оплату", callback_data=f"admin:paylink:{user_id}")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="admin:users")],
        ]
    )


def admin_workers_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="➕ Добавить работника", callback_data="admin:worker:add")],
            [InlineKeyboardButton(text="➖ Удалить работника", callback_data="admin:worker:remove")],
            [InlineKeyboardButton(text="◀️ Назад", callback_data="admin:menu")],
        ]
    )


def admin_back() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="◀️ Главное меню", callback_data="admin:menu")]
        ]
    )


def admin_confirm_payment_kb(order_id: int, client_id: int, amount: float) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Подтвердить оплату", callback_data=f"admin:confirm:{order_id}:{client_id}:{amount}")],
            [InlineKeyboardButton(text="❌ Отклонить", callback_data=f"admin:reject:{order_id}:{client_id}")],
        ]
    )
