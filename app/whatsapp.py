import logging

import httpx

from config import settings

logger = logging.getLogger(__name__)

_BASE = settings.EVOLUTION_API_URL
_INST = settings.EVOLUTION_INSTANCE
_HEADERS = {
    "apikey": settings.EVOLUTION_API_KEY,
    "Content-Type": "application/json",
}


async def send_text(to: str, text: str, typing_delay_ms: int = 1500):
    """Envia mensagem de texto com indicador de digitação automático."""
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(
            f"{_BASE}/message/sendText/{_INST}",
            headers=_HEADERS,
            json={
                "number": to,
                "text": text,
                "options": {
                    "delay": typing_delay_ms,
                    "presence": "composing",
                },
            },
        )
        if resp.status_code not in (200, 201):
            logger.error(f"Falha ao enviar para {to}: {resp.status_code} — {resp.text[:200]}")


async def send_read_receipt(to: str, message_id: str):
    """Marca a mensagem como lida."""
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(
            f"{_BASE}/chat/markMessageAsRead/{_INST}",
            headers=_HEADERS,
            json={
                "readMessages": [
                    {"remoteJid": f"{to}@s.whatsapp.net", "id": message_id, "fromMe": False}
                ]
            },
        )
