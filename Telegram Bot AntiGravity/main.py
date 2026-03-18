import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN
from database.db import init_db
from bot.middlewares.db_middleware import DbSessionMiddleware
from bot.middlewares.anti_spam import AntiSpamMiddleware
from bot.handlers import start, user, order, worker, admin


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    logger.info("Initializing database...")
    await init_db()

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    # Register middlewares
    dp.update.middleware(DbSessionMiddleware())
    dp.message.middleware(AntiSpamMiddleware())

    # Register routers
    dp.include_router(start.router)
    dp.include_router(user.router)
    dp.include_router(order.router)
    dp.include_router(worker.router)
    dp.include_router(admin.router)

    logger.info("Bot is starting...")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    asyncio.run(main())
