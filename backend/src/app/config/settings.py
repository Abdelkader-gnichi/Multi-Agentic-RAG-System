from __future__ import annotations

from typing import Literal

from pydantic import AnyHttpUrl, PostgresDsn, RedisDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    url: str = "postgresql+asyncpg://rag_user:changeme_postgres@postgres:5432/rag_db"
    sync_url: str = "postgresql+psycopg2://rag_user:changeme_postgres@postgres:5432/rag_db"
    pool_size: int = 10
    max_overflow: int = 20
    echo: bool = False

    model_config = SettingsConfigDict(env_prefix="POSTGRES_", extra="ignore")


class ElasticsearchSettings(BaseSettings):
    url: str = "http://elasticsearch:9200"
    index_name: str = "rag_chunks"
    timeout: int = 10

    model_config = SettingsConfigDict(env_prefix="ELASTICSEARCH_", extra="ignore")


class RedisSettings(BaseSettings):
    url: str = "redis://redis:6379/0"
    cache_ttl_seconds: int = 3600
    cache_similarity_threshold: float = 0.92

    model_config = SettingsConfigDict(env_prefix="REDIS_", extra="ignore")


class EmbeddingSettings(BaseSettings):
    provider: Literal["openai", "cohere", "sentence_transformers"] = "openai"
    model: str = "text-embedding-3-large"
    dimension: int = 3072
    api_key: SecretStr | None = None
    base_url: str | None = None

    model_config = SettingsConfigDict(env_prefix="EMBEDDING_", extra="ignore")


class LLMSettings(BaseSettings):
    openrouter_api_key: SecretStr = SecretStr("changeme")
    base_url: str = "https://openrouter.ai/api/v1"
    default_model: str = "openai/gpt-4o"
    fallback_model: str = "openai/gpt-3.5-turbo"
    safety_model: str = "anthropic/claude-sonnet-4-5"
    timeout: int = 30

    model_config = SettingsConfigDict(env_prefix="", extra="ignore")

    @property
    def openrouter_api_key_str(self) -> str:
        return self.openrouter_api_key.get_secret_value()


class AuthSettings(BaseSettings):
    jwt_secret_key: SecretStr = SecretStr("change-me-to-a-long-random-secret")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    jwt_refresh_token_expire_days: int = 7

    model_config = SettingsConfigDict(env_prefix="JWT_", extra="ignore")

    @property
    def secret_key(self) -> str:
        return self.jwt_secret_key.get_secret_value()


class RAGSettings(BaseSettings):
    chunk_size: int = 800
    chunk_overlap: int = 150
    top_k_dense: int = 20
    top_k_sparse: int = 20
    top_k_rerank: int = 5
    rrf_k: int = 60
    mmr_lambda: float = 0.7
    max_context_tokens: int = 4096
    reflection_max_iter: int = 2
    reflection_threshold: float = 0.75

    model_config = SettingsConfigDict(env_prefix="", extra="ignore")


class SMTPSettings(BaseSettings):
    host: str = "smtp.example.com"
    port: int = 587
    user: str = ""
    password: SecretStr = SecretStr("")
    from_address: str = "noreply@example.com"
    use_tls: bool = True

    model_config = SettingsConfigDict(env_prefix="SMTP_", extra="ignore")

    @property
    def password_str(self) -> str:
        return self.password.get_secret_value()


class MockAPISettings(BaseSettings):
    leave_booking_url: str = "http://mock-hr-api:8080/leave"
    meeting_booking_url: str = "http://mock-calendar-api:8080/meetings"
    maintenance_report_url: str = "http://mock-maintenance-api:8080/failures"

    model_config = SettingsConfigDict(env_prefix="", extra="ignore")


class CelerySettings(BaseSettings):
    broker_url: str = "redis://redis:6379/1"
    result_backend: str = "redis://redis:6379/2"

    model_config = SettingsConfigDict(env_prefix="CELERY_", extra="ignore")


class KBWatcherSettings(BaseSettings):
    watch_dir: str = "/data/kb_watch"
    debounce_seconds: float = 2.0

    model_config = SettingsConfigDict(env_prefix="KB_WATCH_", extra="ignore")


class RateLimitSettings(BaseSettings):
    enabled: bool = True
    chat_per_minute: int = 20
    ingest_per_minute: int = 10
    actions_per_minute: int = 30
    default_per_minute: int = 60
    # Comma-separated list of allowed email domains for outbound actions (empty = all allowed)
    email_allowed_domains: str = ""

    model_config = SettingsConfigDict(env_prefix="RATE_LIMIT_", extra="ignore")

    @property
    def allowed_email_domains(self) -> list[str]:
        return [d.strip().lower() for d in self.email_allowed_domains.split(",") if d.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "production"] = "production"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:3000"]

    # Sub-configs
    database: DatabaseSettings = DatabaseSettings()
    elasticsearch: ElasticsearchSettings = ElasticsearchSettings()
    redis: RedisSettings = RedisSettings()
    embedding: EmbeddingSettings = EmbeddingSettings()
    llm: LLMSettings = LLMSettings()
    auth: AuthSettings = AuthSettings()
    rag: RAGSettings = RAGSettings()
    smtp: SMTPSettings = SMTPSettings()
    mock_api: MockAPISettings = MockAPISettings()
    celery: CelerySettings = CelerySettings()
    kb_watcher: KBWatcherSettings = KBWatcherSettings()
    rate_limit: RateLimitSettings = RateLimitSettings()

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    @property
    def log_format(self) -> str:
        return "pretty" if self.is_development else "json"


# Module-level singleton — import this everywhere:
# from app.config.settings import settings
settings = Settings()
