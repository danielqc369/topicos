"""Configuración centralizada del Agente IA cargada desde variables de entorno."""

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=True)


class Settings:
    GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "").strip()
    GROQ_MODEL: str = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b").strip()
    GROQ_API_URL: str = os.getenv(
        "GROQ_API_URL", "https://api.groq.com/openai/v1/chat/completions"
    ).strip()

    CLASIFICADOR_URL: str = os.getenv(
        "CLASIFICADOR_URL", "http://localhost:8000/api/predict"
    ).strip()
    GATEWAY_URL: str = os.getenv("GATEWAY_URL", "http://localhost:8080").strip()
    MS1_URL: str = os.getenv("MS1_URL", "http://localhost:3001").strip()
    MS_RESERVAS_URL: str = os.getenv("MS_RESERVAS_URL", "http://localhost:3002").strip()

    AGENTE_PORT: int = int(os.getenv("AGENTE_PORT", "8010"))
    LOG_TRACES_PATH: Path = BASE_DIR / os.getenv("LOG_TRACES_PATH", "logs/trazas.jsonl")
    LOG_GAPS_PATH: Path = BASE_DIR / os.getenv("LOG_GAPS_PATH", "logs/tool_gaps.jsonl")

    MAX_ITERACIONES: int = 6
    HTTP_TIMEOUT_SECONDS: float = 12.0


settings = Settings()
