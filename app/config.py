import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    # Banco de dados PostgreSQL
    DATABASE_URL: str = os.environ["DATABASE_URL"]

    # OpenRouter (LLM)
    OPENROUTER_API_KEY: str = os.environ["OPENROUTER_API_KEY"]
    OPENROUTER_MODEL: str = os.environ.get("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free")

    # Evolution API (WhatsApp)
    EVOLUTION_API_URL: str = os.environ.get("EVOLUTION_API_URL", "http://evolution-api:8080")
    EVOLUTION_API_KEY: str = os.environ["EVOLUTION_API_KEY"]
    EVOLUTION_INSTANCE: str = os.environ.get("EVOLUTION_INSTANCE", "agente")

    # Negócio
    DONO_WHATSAPP: str = os.environ.get("DONO_WHATSAPP", "")
    GOOGLE_CALENDAR_ID: str = os.environ.get("GOOGLE_CALENDAR_ID", "")


settings = Settings()
