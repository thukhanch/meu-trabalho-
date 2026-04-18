import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    OPENROUTER_API_KEY: str = os.environ["OPENROUTER_API_KEY"]
    OPENROUTER_MODEL: str = os.environ.get("OPENROUTER_MODEL", "meta-llama/llama-3.1-8b-instruct:free")
    EVOLUTION_API_URL: str = os.environ.get("EVOLUTION_API_URL", "http://evolution-api:8080")
    EVOLUTION_API_KEY: str = os.environ["EVOLUTION_API_KEY"]
    EVOLUTION_INSTANCE: str = os.environ.get("EVOLUTION_INSTANCE", "agente")
    OWNER_NUMBER: str = os.environ.get("OWNER_NUMBER", "")
    DB_PATH: str = os.environ.get("DB_PATH", "data/agent.db")


settings = Settings()
