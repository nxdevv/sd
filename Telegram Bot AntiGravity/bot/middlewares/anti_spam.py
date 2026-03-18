import time
from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject
from typing import Any, Callable, Awaitable
from config import CALL_COOLDOWN

# {user_id: last_call_timestamp}
_cooldowns: dict[int, float] = {}

COOLDOWN_TRIGGERS = {"📸 Вызвать фотографа"}


class AntiSpamMiddleware(BaseMiddleware):
    """Rate-limit the 'call photographer' action to once per CALL_COOLDOWN seconds."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message):
            return await handler(event, data)

        text = event.text or ""
        if text.strip() not in COOLDOWN_TRIGGERS:
            return await handler(event, data)

        user_id = event.from_user.id
        now = time.time()
        last = _cooldowns.get(user_id, 0)
        remaining = CALL_COOLDOWN - (now - last)

        if remaining > 0:
            await event.answer(
                f"⏳ Подождите {int(remaining)} сек. перед следующим вызовом фотографа."
            )
            return  # block the handler

        _cooldowns[user_id] = now
        return await handler(event, data)
