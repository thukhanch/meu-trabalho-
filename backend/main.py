import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

from config import settings
from database import init_db, is_paused, pause_chat, resume_chat
from agent import process_message
from whatsapp import send_text, send_read_receipt

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    logger.info("=" * 50)
    logger.info(f"  Agente: {settings.EVOLUTION_INSTANCE}")
    logger.info(f"  Modelo: {settings.OPENROUTER_MODEL}")
    logger.info(f"  Evolution API: {settings.EVOLUTION_API_URL}")
    logger.info("=" * 50)
    yield


app = FastAPI(title="Agente WhatsApp", version="1.0.0", lifespan=lifespan)


# ── helpers ──────────────────────────────────────────────────────────────────

def extract_text(message: dict) -> str | None:
    if "conversation" in message:
        return message["conversation"]
    if "extendedTextMessage" in message:
        return message["extendedTextMessage"].get("text")
    if "imageMessage" in message:
        caption = message["imageMessage"].get("caption", "")
        return f"[imagem enviada] {caption}".strip() if caption else "[imagem enviada]"
    if "audioMessage" in message:
        return "[áudio enviado — ainda não consigo ouvir, pode escrever? 😊]"
    if "documentMessage" in message:
        return "[documento recebido — pode me contar o que precisa? 😊]"
    return None


def normalize_phone(jid: str) -> str:
    return jid.split("@")[0]


async def handle_message(phone: str, name: str, text: str, message_id: str):
    try:
        await send_read_receipt(phone, message_id)
        reply = await process_message(phone, name, text)
        await send_text(phone, reply)
        logger.info(f"→ {phone} ({name}): respondido")
    except Exception as e:
        logger.error(f"Erro ao processar {phone}: {e}")


# ── endpoints ─────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "instance": settings.EVOLUTION_INSTANCE, "model": settings.OPENROUTER_MODEL}


@app.post("/webhook")
async def webhook(request: Request):
    payload = await request.json()

    event = payload.get("event", "")
    if event == "connection.update":
        state = payload.get("data", {}).get("state", "")
        logger.info(f"WhatsApp conexão: {state}")
        return {"status": "ok"}

    if event != "messages.upsert":
        return {"status": "ignored"}

    data = payload.get("data", {})
    key = data.get("key", {})

    if key.get("fromMe"):
        return {"status": "ignored"}

    remote_jid = key.get("remoteJid", "")
    if "@g.us" in remote_jid:
        return {"status": "ignored"}

    message = data.get("message", {})
    text = extract_text(message)
    if not text or not text.strip():
        return {"status": "ignored"}

    phone = normalize_phone(remote_jid)
    name = data.get("pushName") or "Cliente"
    message_id = key.get("id", "")

    logger.info(f"← {phone} ({name}): {text[:60]}")

    if await is_paused(phone):
        logger.info(f"  Chat {phone} pausado — ignorando")
        return {"status": "paused"}

    asyncio.create_task(handle_message(phone, name, text, message_id))
    return {"status": "processing"}


@app.post("/pause/{phone}")
async def pause(phone: str, minutes: int | None = None):
    await pause_chat(phone, minutes)
    msg = f"pausado por {minutes} minutos" if minutes else "pausado indefinidamente"
    logger.info(f"Chat {phone} {msg}")
    return {"status": "paused", "phone": phone, "minutes": minutes}


@app.post("/resume/{phone}")
async def resume(phone: str):
    await resume_chat(phone)
    logger.info(f"Chat {phone} retomado")
    return {"status": "resumed", "phone": phone}


@app.get("/paused")
async def list_paused():
    import aiosqlite
    from config import settings as cfg
    async with aiosqlite.connect(cfg.DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT phone, resume_at FROM paused_chats") as cur:
            rows = await cur.fetchall()
            return [{"phone": r["phone"], "resume_at": r["resume_at"]} for r in rows]
