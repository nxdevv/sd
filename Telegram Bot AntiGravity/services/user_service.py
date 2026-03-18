import logging
import aiosqlite
from config import LEVELS

logger = logging.getLogger(__name__)


def calculate_level(total_spent: float) -> tuple[int, float]:
    """Return (level, discount_percent) based on total_spent."""
    level, discount = 1, 0.0
    for threshold, lvl, disc in LEVELS:
        if total_spent >= threshold:
            level, discount = lvl, float(disc)
    return level, discount


async def get_or_create_user(db: aiosqlite.Connection, user_id: int, username: str | None, full_name: str) -> dict:
    """Get existing user or create new one. Returns user row as dict."""
    async with db.execute("SELECT * FROM users WHERE id = ?", (user_id,)) as cursor:
        row = await cursor.fetchone()

    if row is None:
        await db.execute(
            "INSERT INTO users (id, username, full_name) VALUES (?, ?, ?)",
            (user_id, username, full_name),
        )
        await db.commit()
        logger.info(f"New user registered: {user_id} ({full_name})")
        async with db.execute("SELECT * FROM users WHERE id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()

    return dict(row)


async def get_user_profile(db: aiosqlite.Connection, user_id: int) -> dict | None:
    """Return user profile dict or None."""
    async with db.execute("SELECT * FROM users WHERE id = ?", (user_id,)) as cursor:
        row = await cursor.fetchone()
    return dict(row) if row else None


async def add_spent(db: aiosqlite.Connection, user_id: int, amount: float) -> dict:
    """Add amount to total_spent and recalculate level & discount."""
    async with db.execute("SELECT total_spent FROM users WHERE id = ?", (user_id,)) as cursor:
        row = await cursor.fetchone()

    if row is None:
        raise ValueError(f"User {user_id} not found")

    new_total = row["total_spent"] + amount
    level, discount = calculate_level(new_total)

    await db.execute(
        "UPDATE users SET total_spent = ?, level = ?, discount = ? WHERE id = ?",
        (new_total, level, discount, user_id),
    )
    await db.commit()
    logger.info(f"User {user_id}: +{amount}₸, total={new_total}₸, level={level}")

    return {"total_spent": new_total, "level": level, "discount": discount}


async def get_all_users(db: aiosqlite.Connection) -> list[dict]:
    """Return all users ordered by total_spent desc."""
    async with db.execute("SELECT * FROM users ORDER BY total_spent DESC") as cursor:
        rows = await cursor.fetchall()
    return [dict(r) for r in rows]


# ─── Workers ────────────────────────────────────────────────────────────────

async def add_worker(db: aiosqlite.Connection, worker_id: int, full_name: str, username: str | None):
    """Add a new worker."""
    await db.execute(
        "INSERT OR REPLACE INTO workers (id, full_name, username) VALUES (?, ?, ?)",
        (worker_id, full_name, username),
    )
    await db.commit()
    logger.info(f"Worker added: {worker_id} ({full_name})")


async def remove_worker(db: aiosqlite.Connection, worker_id: int):
    """Deactivate a worker."""
    await db.execute("UPDATE workers SET is_active = 0 WHERE id = ?", (worker_id,))
    await db.commit()
    logger.info(f"Worker deactivated: {worker_id}")


async def get_all_workers(db: aiosqlite.Connection) -> list[dict]:
    """Return all active workers."""
    async with db.execute("SELECT * FROM workers WHERE is_active = 1") as cursor:
        rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def get_worker(db: aiosqlite.Connection, worker_id: int) -> dict | None:
    """Return a single worker by id."""
    async with db.execute("SELECT * FROM workers WHERE id = ?", (worker_id,)) as cursor:
        row = await cursor.fetchone()
    return dict(row) if row else None
