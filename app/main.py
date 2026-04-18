"""
Ponto de entrada da aplicação.

Endpoints:
  POST /webhook         — recebe eventos da Evolution API
  GET  /health          — status do serviço
  POST /pause/{phone}   — pausa o bot para um número
  POST /resume/{phone}  — retoma o bot para um número
  GET  /paused          — lista chats pausados
"""
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from config import settings
from database import init_db, close_pool, is_paused, pause_chat, resume_chat, get_pool
from agent import process_message
from whatsapp import send_read_receipt

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    logger.info("=" * 52)
    logger.info(f"  Instância WhatsApp : {settings.EVOLUTION_INSTANCE}")
    logger.info(f"  Modelo LLM         : {settings.OPENROUTER_MODEL}")
    logger.info(f"  Evolution API      : {settings.EVOLUTION_API_URL}")
    logger.info(f"  Google Calendar    : {'✓ ativo' if settings.GOOGLE_CALENDAR_ID else '— não configurado'}")
    logger.info("=" * 52)
    yield
    await close_pool()


app = FastAPI(title="Salgaderia Bot", version="1.0.0", lifespan=lifespan)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_text(message: dict) -> str | None:
    """Extrai o texto de diferentes tipos de mensagem WhatsApp."""
    if "conversation" in message:
        return message["conversation"]
    if "extendedTextMessage" in message:
        return message["extendedTextMessage"].get("text")
    if "imageMessage" in message:
        caption = message["imageMessage"].get("caption", "")
        return f"[Imagem recebida{': ' + caption if caption else ''}]"
    if "audioMessage" in message:
        return "⚠️ Recebi um áudio! Pode escrever sua mensagem? Ainda não consigo ouvir 😊"
    if "documentMessage" in message:
        return "📄 Recebi um documento! Pode me dizer o que precisa? 😊"
    return None


def _normalize_phone(jid: str) -> str:
    return jid.split("@")[0]


# ── Webhook ───────────────────────────────────────────────────────────────────

@app.post("/webhook")
async def webhook(request: Request):
    payload = await request.json()
    event = payload.get("event", "")

    # Log de status de conexão WhatsApp
    if event == "connection.update":
        state = payload.get("data", {}).get("state", "?")
        logger.info(f"WhatsApp estado: {state}")
        return {"status": "ok"}

    if event != "messages.upsert":
        return {"status": "ignored"}

    data = payload.get("data", {})
    key = data.get("key", {})

    # Ignora mensagens enviadas pelo próprio bot
    if key.get("fromMe"):
        return {"status": "ignored"}

    remote_jid = key.get("remoteJid", "")

    # Ignora mensagens de grupos
    if "@g.us" in remote_jid:
        return {"status": "ignored"}

    message = data.get("message", {})
    text = _extract_text(message)
    if not text or not text.strip():
        return {"status": "ignored"}

    phone = _normalize_phone(remote_jid)
    name = (data.get("pushName") or "Cliente")[:100].replace("'", "").replace('"', "")
    message_id = key.get("id", "")

    logger.info(f"← {phone} ({name}): {text[:70]}")

    # Verifica se o chat está pausado (dono assumiu o atendimento)
    if await is_paused(phone):
        logger.info(f"  Chat {phone} pausado — ignorando")
        return {"status": "paused"}

    # Marca como lida e processa em background (não bloqueia o webhook)
    asyncio.create_task(_safe_process(phone, name, text, message_id))
    return {"status": "processing"}


async def _safe_process(phone: str, name: str, text: str, message_id: str):
    try:
        await send_read_receipt(phone, message_id)
        await process_message(phone, name, text)
    except Exception as e:
        logger.error(f"Erro crítico ao processar {phone}: {e}")


# ── Controle do bot ───────────────────────────────────────────────────────────

@app.post("/pause/{phone}")
async def pause(phone: str, minutes: int | None = None):
    """Pausa o bot para um número. minutes=None = pausa indefinida."""
    await pause_chat(phone, minutes)
    logger.info(f"Chat {phone} pausado (minutes={minutes})")
    return {"status": "paused", "phone": phone, "minutes": minutes}


@app.post("/resume/{phone}")
async def resume(phone: str):
    """Retoma o bot para um número pausado."""
    await resume_chat(phone)
    logger.info(f"Chat {phone} retomado")
    return {"status": "resumed", "phone": phone}


@app.get("/paused")
async def list_paused():
    """Lista todos os chats pausados."""
    pool = await get_pool()
    rows = await pool.fetch("SELECT telefone, resume_at FROM paused_chats ORDER BY telefone")
    return [{"phone": r["telefone"], "resume_at": str(r["resume_at"]) if r["resume_at"] else None} for r in rows]


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "instance": settings.EVOLUTION_INSTANCE,
        "model": settings.OPENROUTER_MODEL,
    }
