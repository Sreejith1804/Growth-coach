from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./dev.db"
    jwt_secret: str = Field(min_length=32)  # no default: refuse to start without it
    access_minutes: int = 15
    refresh_days: int = 30
    timezone: str = "Asia/Kolkata"
    llm_provider: str = "stub"  # comma list, tried in order: nim,groq
    stt_provider: str = "groq"
    tts_provider: str = "none"  # or kokoro
    groq_api_key: str = ""
    nvidia_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    nim_model: str = ""  # NIM is skipped until this and its key are set
    stt_model: str = "whisper-large-v3-turbo"
    audio_dir: str = "./data/audio"


settings = Settings()
