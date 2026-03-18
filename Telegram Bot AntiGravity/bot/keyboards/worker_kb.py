from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def order_actions(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Принять", callback_data=f"order:accept:{order_id}"),
                InlineKeyboardButton(text="❌ Отклонить", callback_data=f"order:decline:{order_id}"),
            ]
        ]
    )


def order_ready_actions(order_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="📸 Фото готово / Указать цену", callback_data=f"order:ready:{order_id}")]
        ]
    )
