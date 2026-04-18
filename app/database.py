import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import asyncpg

from config import settings

logger = logging.getLogger(__name__)

_pool: asyncpg.Pool | None = None


async def _json_encoder(value):
    return json.dumps(value)


async def _json_decoder(value):
    return json.loads(value)


async def _init_conn(conn: asyncpg.Connection):
    await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")
    await conn.set_type_codec("json", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")


async def get_pool() -> asyncpg.Pool:
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(
            settings.DATABASE_URL,
            min_size=2,
            max_size=10,
            init=_init_conn,
        )
    return _pool


async def close_pool():
    global _pool
    if _pool:
        await _pool.close()
        _pool = None


# ── Schema ────────────────────────────────────────────────────────────────────

async def init_db():
    """Aplica o schema SQL na inicialização do app."""
    schema_path = Path(__file__).parent.parent / "database" / "schema.sql"
    if not schema_path.exists():
        logger.warning("schema.sql não encontrado, pulando init_db")
        return
    sql = schema_path.read_text()
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(sql)
    logger.info("Schema aplicado com sucesso")


# ── Clientes ──────────────────────────────────────────────────────────────────

async def upsert_client(telefone: str, nome: str) -> int:
    pool = await get_pool()
    row = await pool.fetchrow(
        """
        INSERT INTO clientes (telefone, nome)
        VALUES ($1, $2)
        ON CONFLICT (telefone) DO UPDATE
            SET nome = EXCLUDED.nome, atualizado_em = NOW()
        RETURNING id
        """,
        telefone,
        nome,
    )
    return row["id"]


# ── Sessões / Histórico ───────────────────────────────────────────────────────

async def get_session(telefone: str) -> dict | None:
    pool = await get_pool()
    row = await pool.fetchrow(
        """
        SELECT s.historico, s.estado, s.pedido_em_andamento
        FROM sessoes s
        JOIN clientes c ON c.id = s.cliente_id
        WHERE c.telefone = $1
        """,
        telefone,
    )
    return dict(row) if row else None


async def save_session(telefone: str, historico: list, estado: str = "ativo", pedido: dict | None = None):
    pool = await get_pool()
    await pool.execute(
        """
        INSERT INTO sessoes (cliente_id, historico, estado, pedido_em_andamento)
            SELECT id, $2, $3, $4 FROM clientes WHERE telefone = $1
        ON CONFLICT (cliente_id) DO UPDATE
            SET historico            = EXCLUDED.historico,
                estado               = EXCLUDED.estado,
                pedido_em_andamento  = EXCLUDED.pedido_em_andamento,
                atualizado_em        = NOW()
        """,
        telefone,
        historico,
        estado,
        pedido,
    )


# ── Pedidos ───────────────────────────────────────────────────────────────────

async def save_order(
    telefone: str,
    produto: str,
    quantidade: int,
    valor_total: float,
    data_retirada: datetime,
    google_event_id: str = "",
) -> int:
    pool = await get_pool()
    row = await pool.fetchrow(
        """
        INSERT INTO pedidos (cliente_id, produto, quantidade, valor_total, data_retirada, google_event_id)
            SELECT id, $2, $3, $4, $5, $6 FROM clientes WHERE telefone = $1
        RETURNING id
        """,
        telefone,
        produto,
        quantidade,
        valor_total,
        data_retirada,
        google_event_id,
    )
    return row["id"]


# ── Pausa de chats ────────────────────────────────────────────────────────────

async def is_paused(telefone: str) -> bool:
    pool = await get_pool()
    row = await pool.fetchrow("SELECT resume_at FROM paused_chats WHERE telefone = $1", telefone)
    if row is None:
        return False
    if row["resume_at"] is None:
        return True
    if datetime.now() >= row["resume_at"]:
        await pool.execute("DELETE FROM paused_chats WHERE telefone = $1", telefone)
        return False
    return True


async def pause_chat(telefone: str, minutes: int | None = None):
    resume_at = (datetime.now() + timedelta(minutes=minutes)) if minutes else None
    pool = await get_pool()
    await pool.execute(
        "INSERT INTO paused_chats (telefone, resume_at) VALUES ($1, $2) ON CONFLICT (telefone) DO UPDATE SET resume_at = $2",
        telefone,
        resume_at,
    )


async def resume_chat(telefone: str):
    pool = await get_pool()
    await pool.execute("DELETE FROM paused_chats WHERE telefone = $1", telefone)
