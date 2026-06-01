from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Stocky"
    database_url: str = "sqlite:///./stocky.db"
    allow_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    kilo_api_key: str | None = None
    llm_base_url: str = "https://api.kilo.ai/api/gateway"
    llm_model: str = "stepfun/step-3.5-flash:free"
    llm_temperature: float = Field(default=0.2, ge=0, le=2)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.allow_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

