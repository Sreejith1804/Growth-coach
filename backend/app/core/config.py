from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./dev.db"
    jwt_secret: str = Field(min_length=32)  # no default: refuse to start without it
    access_minutes: int = 15
    refresh_days: int = 30
    timezone: str = "Asia/Kolkata"
    llm_provider: str = "stub"

settings = Settings()
