from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import AliasChoices, Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables / .env file."""

    app_name: str = "AI Text Extractor"
    groq_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("GROQ_API_KEY", "GOOGLE_API_KEY", "API_KEY"),
    )
    groq_model: str = "openai/gpt-oss-20b"
    groq_timeout_seconds: float = 30.0
    max_text_length: int = 5000

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )


settings = Settings()
