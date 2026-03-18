from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from typing import Any, Callable, Awaitable
from database.db import get_db
import aiosqlite


class DbSessionMiddleware(BaseMiddleware):
    """Opens a DB connection per update and closes it after handler finishes."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        db: aiosqlite.Connection = await get_db()
        try:
            data["db"] = db
            return await handler(event, data)
        finally:
            await db.close()
