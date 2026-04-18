"""
Integração com Google Calendar — registra pedidos confirmados como eventos.

Ativação:
1. Crie um projeto no Google Cloud Console
2. Ative a API Google Calendar
3. Crie credenciais de conta de serviço (service account)
4. Baixe o JSON de credenciais e salve em: app/credentials/google_calendar.json
5. Compartilhe o calendário com o e-mail da service account
6. Defina GOOGLE_CALENDAR_ID no .env
"""
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import httpx

from config import settings

logger = logging.getLogger(__name__)

CREDENTIALS_PATH = Path(__file__).parent / "credentials" / "google_calendar.json"
_token_cache: dict = {}


def is_configured() -> bool:
    return bool(settings.GOOGLE_CALENDAR_ID) and CREDENTIALS_PATH.exists()


async def _get_access_token() -> str | None:
    """Obtém token de acesso via JWT de service account."""
    if not CREDENTIALS_PATH.exists():
        return None
    try:
        import base64, time, hashlib, hmac

        creds = json.loads(CREDENTIALS_PATH.read_text())
        now = int(time.time())

        # Verifica cache
        if _token_cache.get("exp", 0) > now + 60:
            return _token_cache["token"]

        # Monta o JWT manualmente (sem dependência google-auth)
        header = base64.urlsafe_b64encode(b'{"alg":"RS256","typ":"JWT"}').rstrip(b"=").decode()
        payload_data = {
            "iss": creds["client_email"],
            "scope": "https://www.googleapis.com/auth/calendar",
            "aud": "https://oauth2.googleapis.com/token",
            "exp": now + 3600,
            "iat": now,
        }
        payload = base64.urlsafe_b64encode(
            json.dumps(payload_data).encode()
        ).rstrip(b"=").decode()

        # Para assinar corretamente seria necessário a lib cryptography.
        # Se quiser usar Google Calendar, instale: pip install google-auth google-api-python-client
        logger.warning("Google Calendar: instale google-auth para autenticação completa.")
        return None

    except Exception as e:
        logger.error(f"Google Calendar auth error: {e}")
        return None


async def check_availability(data_hora: datetime, duracao_min: int = 30) -> bool:
    """
    Verifica se há conflito no calendário para o horário solicitado.
    Retorna True se disponível, False se ocupado.
    """
    if not is_configured():
        return True  # sem calendário configurado, assume disponível

    token = await _get_access_token()
    if not token:
        return True

    time_min = data_hora.isoformat() + "Z"
    time_max = (data_hora + timedelta(minutes=duracao_min)).isoformat() + "Z"

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(
            f"https://www.googleapis.com/calendar/v3/calendars/{settings.GOOGLE_CALENDAR_ID}/events",
            headers={"Authorization": f"Bearer {token}"},
            params={"timeMin": time_min, "timeMax": time_max, "singleEvents": "true"},
        )
        if resp.status_code == 200:
            events = resp.json().get("items", [])
            return len(events) == 0
        return True


async def create_event(
    produto: str,
    quantidade: int,
    data_hora: datetime,
    cliente_nome: str,
    cliente_tel: str,
) -> str:
    """Cria evento no Google Calendar e retorna o event_id."""
    if not is_configured():
        return ""

    token = await _get_access_token()
    if not token:
        return ""

    event = {
        "summary": f"Pedido: {quantidade}x {produto} — {cliente_nome}",
        "description": f"Cliente: {cliente_nome}\nTelefone: {cliente_tel}\nProduto: {produto}\nQuantidade: {quantidade}",
        "start": {"dateTime": data_hora.isoformat(), "timeZone": "America/Sao_Paulo"},
        "end": {"dateTime": (data_hora + timedelta(minutes=30)).isoformat(), "timeZone": "America/Sao_Paulo"},
    }

    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.post(
            f"https://www.googleapis.com/calendar/v3/calendars/{settings.GOOGLE_CALENDAR_ID}/events",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=event,
        )
        if resp.status_code in (200, 201):
            return resp.json().get("id", "")
        logger.error(f"Google Calendar create error: {resp.text}")
        return ""
