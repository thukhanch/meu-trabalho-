import logging
import httpx
from config import settings
from database import get_history, save_message
from prompts import SYSTEM_PROMPT, AGENT_NAME, BUSINESS_NAME, BUSINESS_INFO

logger = logging.getLogger(__name__)

FALLBACK_MSG = "Ops, tive uma dificuldade técnica agora! Pode repetir sua mensagem? 😊"


def build_system_prompt(customer_name: str) -> str:
    return SYSTEM_PROMPT.format(
        agent_name=AGENT_NAME,
        business_name=BUSINESS_NAME,
        business_info=BUSINESS_INFO,
        customer_name=customer_name,
    )


async def process_message(phone: str, name: str, text: str) -> str:
    history = await get_history(phone)
    messages = [*history, {"role": "user", "content": text}]

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
                    "HTTP-Referer": "http://localhost:3000",
                    "X-Title": "Agente WhatsApp",
                },
                json={
                    "model": settings.OPENROUTER_MODEL,
                    "messages": [
                        {"role": "system", "content": build_system_prompt(name)},
                        *messages,
                    ],
                    "max_tokens": 600,
                    "temperature": 0.75,
                },
            )

        if resp.status_code != 200:
            logger.error(f"OpenRouter erro {resp.status_code}: {resp.text[:200]}")
            return FALLBACK_MSG

        data = resp.json()
        reply = data["choices"][0]["message"]["content"].strip()

        await save_message(phone, "user", text)
        await save_message(phone, "assistant", reply)

        return reply

    except httpx.TimeoutException:
        logger.error(f"Timeout ao chamar OpenRouter para {phone}")
        return FALLBACK_MSG
    except Exception as e:
        logger.error(f"Erro inesperado para {phone}: {e}")
        return FALLBACK_MSG
