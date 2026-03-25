from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # OpenAI key — optional in .env; users can provide via X-OpenAI-Key header instead
    openai_api_key: str = ""

    # Internal auth key — fixed default for local installs
    api_key: str = "veridict-local"

    # Optional with sensible defaults
    serper_api_key: str = ""
    redis_url: str = "redis://localhost:6379"
    database_url: str = "postgresql+asyncpg://localhost/veridict"

    app_version: str = "0.1.0"
    debug: bool = False

    # CORS allowed origins (comma-separated in env)
    allowed_origins: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:5174",
    ]


settings = Settings()  # type: ignore[call-arg]
