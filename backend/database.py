import os
import aiosqlite
from datetime import datetime, timedelta
from config import settings

DB = settings.DB_PATH


async def init_db():
    os.makedirs(os.path.dirname(DB) if os.path.dirname(DB) else ".", exist_ok=True)
    async with aiosqlite.connect(DB) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                phone    TEXT    NOT NULL,
                role     TEXT    NOT NULL,
                content  TEXT    NOT NULL,
                ts       DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("CREATE INDEX IF NOT EXISTS idx_msg_phone ON messages(phone, ts)")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS paused_chats (
                phone     TEXT PRIMARY KEY,
                resume_at DATETIME
            )
        """)
        await db.commit()


async def save_message(phone: str, role: str, content: str):
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT INTO messages (phone, role, content) VALUES (?, ?, ?)",
            (phone, role, content),
        )
        await db.commit()


async def get_history(phone: str, limit: int = 12) -> list[dict]:
    async with aiosqlite.connect(DB) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """
            SELECT role, content FROM (
                SELECT role, content, ts FROM messages
                WHERE phone = ?
                ORDER BY ts DESC LIMIT ?
            ) ORDER BY ts ASC
            """,
            (phone, limit),
        ) as cur:
            rows = await cur.fetchall()
            return [{"role": r["role"], "content": r["content"]} for r in rows]


async def is_paused(phone: str) -> bool:
    async with aiosqlite.connect(DB) as db:
        async with db.execute(
            "SELECT resume_at FROM paused_chats WHERE phone = ?", (phone,)
        ) as cur:
            row = await cur.fetchone()
            if row is None:
                return False
            if row[0] is None:
                return True
            resume_at = datetime.fromisoformat(row[0])
            if datetime.now() >= resume_at:
                await db.execute("DELETE FROM paused_chats WHERE phone = ?", (phone,))
                await db.commit()
                return False
            return True


async def pause_chat(phone: str, minutes: int | None = None):
    resume_at = None
    if minutes:
        resume_at = (datetime.now() + timedelta(minutes=minutes)).isoformat()
    async with aiosqlite.connect(DB) as db:
        await db.execute(
            "INSERT OR REPLACE INTO paused_chats (phone, resume_at) VALUES (?, ?)",
            (phone, resume_at),
        )
        await db.commit()


async def resume_chat(phone: str):
    async with aiosqlite.connect(DB) as db:
        await db.execute("DELETE FROM paused_chats WHERE phone = ?", (phone,))
        await db.commit()
