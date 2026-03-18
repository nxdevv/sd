import logging
import aiosqlite

logger = logging.getLogger(__name__)


async def create_order(db: aiosqlite.Connection, client_id: int, location: str, comment: str) -> int:
    """Create a new order, return its id."""
    async with db.execute(
        "INSERT INTO orders (client_id, location, comment) VALUES (?, ?, ?)",
        (client_id, location, comment),
    ) as cursor:
        order_id = cursor.lastrowid
    await db.commit()
    logger.info(f"Order #{order_id} created by client {client_id}")
    return order_id


async def get_order(db: aiosqlite.Connection, order_id: int) -> dict | None:
    """Return an order by id."""
    async with db.execute("SELECT * FROM orders WHERE id = ?", (order_id,)) as cursor:
        row = await cursor.fetchone()
    return dict(row) if row else None


async def accept_order(db: aiosqlite.Connection, order_id: int, worker_id: int) -> bool:
    """Accept an order. Returns False if already taken."""
    async with db.execute("SELECT status FROM orders WHERE id = ?", (order_id,)) as cursor:
        row = await cursor.fetchone()

    if row is None or row["status"] != "pending":
        return False

    await db.execute(
        "UPDATE orders SET worker_id = ?, status = 'accepted', accepted_at = datetime('now','localtime') WHERE id = ?",
        (worker_id, order_id),
    )
    await db.commit()
    logger.info(f"Order #{order_id} accepted by worker {worker_id}")
    return True


async def cancel_order(db: aiosqlite.Connection, order_id: int, worker_id: int) -> bool:
    """Cancel order by worker. Returns False if order is not pending."""
    async with db.execute("SELECT status FROM orders WHERE id = ?", (order_id,)) as cursor:
        row = await cursor.fetchone()

    if row is None or row["status"] != "pending":
        return False

    await db.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,))
    await db.commit()
    logger.info(f"Order #{order_id} cancelled by worker {worker_id}")
    return True


async def get_active_orders(db: aiosqlite.Connection) -> list[dict]:
    """Return all pending orders."""
    async with db.execute(
        "SELECT o.*, u.full_name AS client_name, u.username AS client_username "
        "FROM orders o JOIN users u ON o.client_id = u.id "
        "WHERE o.status = 'pending' ORDER BY o.created_at DESC"
    ) as cursor:
        rows = await cursor.fetchall()
    return [dict(r) for r in rows]


async def get_order_logs(db: aiosqlite.Connection, limit: int = 30) -> list[dict]:
    """Return recent order logs."""
    async with db.execute(
        "SELECT o.*, u.full_name AS client_name, w.full_name AS worker_name "
        "FROM orders o "
        "JOIN users u ON o.client_id = u.id "
        "LEFT JOIN workers w ON o.worker_id = w.id "
        "ORDER BY o.created_at DESC LIMIT ?",
        (limit,),
    ) as cursor:
        rows = await cursor.fetchall()
    return [dict(r) for r in rows]
