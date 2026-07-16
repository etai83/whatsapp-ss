"""Application configuration loaded from environment variables."""
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import Literal
import os


class Settings(BaseSettings):
    # Demo
    demo_mode: bool = Field(default=True, alias="DEMO_MODE")

    # Auth
    secret_key: str = Field(default="changeme", alias="SECRET_KEY")
    pin_hash: str = Field(default="", alias="PIN_HASH")

    # CORS
    allowed_origins: list[str] = Field(
        default=["http://localhost:8000", "http://127.0.0.1:8000", "http://localhost:3000"],
        alias="ALLOWED_ORIGINS",
    )

    # Gemini
    gemini_api_key: str = Field(default="", alias="GEMINI_API_KEY")
    gemini_embedding_model: str = Field(
        default="models/gemini-embedding-2",
        alias="GEMINI_EMBEDDING_MODEL",
    )
    gemini_chat_model: str = Field(
        default="gemini-2.5-flash", alias="GEMINI_CHAT_MODEL"
    )

    # Ollama
    ollama_base_url: str = Field(
        default="http://localhost:11434", alias="OLLAMA_BASE_URL"
    )
    ollama_model: str = Field(default="gemma3:12b", alias="OLLAMA_MODEL")

    # LLM backend
    llm_backend: Literal["gemini", "ollama"] = Field(
        default="gemini", alias="LLM_BACKEND"
    )

    # Google Drive
    google_drive_folder_id: str = Field(default="", alias="GOOGLE_DRIVE_FOLDER_ID")
    google_service_account_path: str = Field(
        default="./service_account.json", alias="GOOGLE_SERVICE_ACCOUNT_PATH"
    )

    # ChromaDB
    chroma_db_path: str = Field(default="./chroma_db", alias="CHROMA_DB_PATH")

    # Sync daemon
    sync_hour: int = Field(default=2, alias="SYNC_HOUR")
    sync_minute: int = Field(default=0, alias="SYNC_MINUTE")
    sync_limit: int = Field(default=1000, alias="SYNC_LIMIT")
    high_water_mark_path: str = Field(
        default="./daemon_state.json", alias="HIGH_WATER_MARK_PATH"
    )
    max_chats: int = Field(default=100, alias="MAX_CHATS")

    # Notifications
    smtp_host: str = Field(default="smtp.gmail.com", alias="SMTP_HOST")
    smtp_port: int = Field(default=587, alias="SMTP_PORT")
    smtp_user: str = Field(default="", alias="SMTP_USER")
    smtp_password: str = Field(default="", alias="SMTP_PASSWORD")
    notify_email: str = Field(default="", alias="NOTIFY_EMAIL")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "populate_by_name": True}


def load_settings_from_json(settings: Settings) -> None:
    import json
    from pathlib import Path
    settings_file = Path("./settings.json")
    if settings_file.exists():
        try:
            stored = json.loads(settings_file.read_text())
            if "llm_backend" in stored:
                settings.llm_backend = stored["llm_backend"]
            if "ollama_model" in stored:
                settings.ollama_model = stored["ollama_model"]
            if "ollama_base_url" in stored:
                settings.ollama_base_url = stored["ollama_base_url"]
            if "gemini_api_key" in stored:
                settings.gemini_api_key = stored["gemini_api_key"]
            if "sync_hour" in stored:
                settings.sync_hour = int(stored["sync_hour"])
            if "sync_minute" in stored:
                settings.sync_minute = int(stored["sync_minute"])
            if "sync_limit" in stored:
                settings.sync_limit = int(stored["sync_limit"])
            if "pin_hash" in stored:
                settings.pin_hash = stored["pin_hash"]
            if "allowed_origins" in stored:
                settings.allowed_origins = stored["allowed_origins"]
            
            # Handle drive sync
            drive_enabled = stored.get("drive_sync_enabled", False)
            drive_id = stored.get("drive_folder_id", "")
            if drive_enabled and drive_id:
                settings.google_drive_folder_id = drive_id
            else:
                settings.google_drive_folder_id = ""
        except Exception as e:
            from loguru import logger
            logger.error(f"Error loading settings from settings.json: {e}")


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
        load_settings_from_json(_settings)
    return _settings
