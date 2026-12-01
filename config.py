from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "JanDrishti AI API"
    app_env: str = "development"
    demo_mode: bool = True
    database_url: str = "sqlite:///./jandrishti.db"
    cors_origins: str = "http://localhost:3000"
    admin_api_key: str = ""
    max_upload_mb: int = 10
    similarity_threshold: float = 0.78
    embedding_backend: str = "tfidf"  # tfidf or sentence-transformers
    embedding_model_name: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
