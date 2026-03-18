import aiosqlite
import sqlite3
from config import DB_PATH


async def get_db() -> aiosqlite.Connection:
    """Open and return a database connection."""
    db = await aiosqlite.connect(DB_PATH)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    return db


async def init_db():
    """Create all tables on startup."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id          INTEGER PRIMARY KEY,
                username    TEXT,
                full_name   TEXT NOT NULL,
                total_spent REAL NOT NULL DEFAULT 0,
                level       INTEGER NOT NULL DEFAULT 1,
                discount    REAL NOT NULL DEFAULT 0,
                created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS workers (
                id          INTEGER PRIMARY KEY,
                full_name   TEXT NOT NULL,
                username    TEXT,
                is_active   INTEGER NOT NULL DEFAULT 1,
                added_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS orders (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id   INTEGER NOT NULL REFERENCES users(id),
                worker_id   INTEGER REFERENCES workers(id),
                location    TEXT NOT NULL,
                comment     TEXT NOT NULL DEFAULT '',
                price       REAL NOT NULL DEFAULT 0,
                status      TEXT NOT NULL DEFAULT 'pending',
                created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                accepted_at TEXT
            );
        """)
        await db.commit()

        # Simple migration: add price column if it doesn't exist yet
        try:
            await db.execute("ALTER TABLE orders ADD COLUMN price REAL NOT NULL DEFAULT 0")
            await db.commit()
        except sqlite3.OperationalError:
            pass
