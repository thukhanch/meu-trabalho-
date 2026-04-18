"""
Orquestrador principal — substitui completamente o n8n.

Implementa o fluxo dos nodes originais:
  Webhook → Filtrar → Upsert Cliente → Buscar Sessão →
  Preparar IA → OpenRouter → Processar Resposta →
  Salvar Histórico → IF Handoff? → Enviar Resposta / Notificar Dono
"""
import logging
import re
from datetime import datetime

import httpx

from config import settings
from database import get_session, save_session, upsert_client, save_order, is_paused
from prompts import build_system_prompt
from whatsapp import send_text
import calendar_api as gcal

logger = logging.getLogger(__name__)

FALLBACK = "Desculpe, tive uma dificuldade técnica! Pode repetir sua mensagem? 😊"

# Regex para capturar pedido confirmado: [PEDIDO:produto:quantidade:AAAA-MM-DDTHH:MM]
_PEDIDO_RE = re.compile(r"\[PEDIDO:([^:]+):(\d+):([^\]]+)\]", re.IGNORECASE)


# ── LLM ──────────────────────────────────────────────────────────────────────

async def _call_llm(messages: list[dict], customer_name: str) -> str:
    system = build_system_prompt(customer_name)
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "HTTP-Referer": "http://localhost:3000",
                    "X-Title": "Salgaderia Bot",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.OPENROUTER_MODEL,
                    "messages": [{"role": "system", "content": system}, *messages],
                    "max_tokens": 600,
                    "temperature": 0.75,
                },
            )
        if resp.status_code != 200:
            logger.error(f"OpenRouter {resp.status_code}: {resp.text[:300]}")
            return FALLBACK
        return resp.json()["choices"][0]["message"]["content"].strip()

    except httpx.TimeoutException:
        logger.error("OpenRouter timeout")
        return FALLBACK
    except Exception as e:
        logger.error(f"OpenRouter erro: {e}")
        return FALLBACK


# ── Processamento de tags especiais ──────────────────────────────────────────

async def _handle_pedido_tag(resposta: str, telefone: str, nome: str) -> str:
    """Extrai [PEDIDO:...] da resposta, registra no banco e no Google Calendar."""
    match = _PEDIDO_RE.search(resposta)
    if not match:
        return resposta

    produto = match.group(1).strip().lower()
    quantidade = int(match.group(2))
    data_str = match.group(3).strip()

    try:
        data_retirada = datetime.fromisoformat(data_str)
    except ValueError:
        logger.warning(f"Data inválida no pedido: {data_str}")
        return resposta.replace(match.group(0), "").strip()

    # Salva no PostgreSQL
    event_id = ""
    if gcal.is_configured():
        event_id = await gcal.create_event(produto, quantidade, data_retirada, nome, telefone)

    try:
        pedido_id = await save_order(
            telefone=telefone,
            produto=produto,
            quantidade=quantidade,
            valor_total=0.0,  # será calculado pelo agente na resposta
            data_retirada=data_retirada,
            google_event_id=event_id,
        )
        logger.info(f"Pedido #{pedido_id} registrado: {quantidade}x {produto} para {data_retirada}")
    except Exception as e:
        logger.error(f"Erro ao salvar pedido: {e}")

    # Remove a tag da resposta final para o cliente
    return resposta.replace(match.group(0), "").strip()


async def _notify_owner(telefone: str, nome: str, ultimo_texto: str):
    """Notifica o dono quando o cliente solicita atendimento humano."""
    if not settings.DONO_WHATSAPP:
        logger.warning("DONO_WHATSAPP não configurado — handoff ignorado")
        return
    msg = (
        f"🔔 *ATENDIMENTO HUMANO SOLICITADO*\n\n"
        f"👤 Cliente: {nome}\n"
        f"📱 Número: {telefone}\n"
        f'💬 Última mensagem: "{ultimo_texto}"'
    )
    await send_text(settings.DONO_WHATSAPP, msg, typing_delay_ms=500)
    logger.info(f"Dono notificado sobre handoff de {telefone}")


# ── Fluxo principal ───────────────────────────────────────────────────────────

async def process_message(telefone: str, nome: str, texto: str):
    """
    Fluxo completo equivalente ao workflow n8n:
    1. Upsert cliente
    2. Buscar sessão/histórico
    3. Chamar LLM
    4. Processar resposta (tags especiais)
    5. Salvar histórico
    6. Enviar resposta ou acionar handoff
    """
    # Node: Upsert Cliente
    await upsert_client(telefone, nome)

    # Node: Buscar Sessão
    sessao = await get_session(telefone)
    historico: list[dict] = sessao["historico"] if sessao else []

    # Node: Preparar Requisição IA + Chamar OpenRouter
    messages = [*historico[-10:], {"role": "user", "content": texto}]
    resposta_raw = await _call_llm(messages, nome)

    # Node: Processar Resposta — detecta handoff
    is_handoff = resposta_raw.startswith("[TRANSFERIR]")
    resposta = resposta_raw.replace("[TRANSFERIR]", "").strip() if is_handoff else resposta_raw

    # Processa pedido confirmado (cria evento no Google Calendar e salva no banco)
    resposta = await _handle_pedido_tag(resposta, telefone, nome)

    # Node: Salvar Histórico (mantém últimas 20 mensagens)
    novo_historico = [
        *historico,
        {"role": "user", "content": texto},
        {"role": "assistant", "content": resposta},
    ][-20:]
    await save_session(telefone, novo_historico)

    # Node: IF Handoff?
    if is_handoff:
        await send_text(telefone, resposta or "Vou chamar o responsável! Um momento 😊")
        await _notify_owner(telefone, nome, texto)
    else:
        await send_text(telefone, resposta)

    logger.info(f"→ {telefone} ({nome}) | handoff={is_handoff} | resp={resposta[:60]}")
