from __future__ import annotations

from functools import lru_cache

from app.config.settings import EmbeddingSettings
from app.embeddings.base import BaseEmbedder


@lru_cache(maxsize=1)
def get_embedder(settings: EmbeddingSettings | None = None) -> BaseEmbedder:
    """Factory that returns the configured embedder singleton."""
    from app.config.settings import settings as _settings

    cfg = settings or _settings.embedding

    if cfg.provider == "openai":
        from app.embeddings.openai_embedder import OpenAIEmbedder

        return OpenAIEmbedder(
            model=cfg.model,
            api_key=cfg.api_key.get_secret_value() if cfg.api_key else None,
            base_url=cfg.base_url,
            dim=cfg.dimension,
        )

    if cfg.provider == "cohere":
        from app.embeddings.cohere_embedder import CohereEmbedder

        return CohereEmbedder(
            model=cfg.model,
            api_key=cfg.api_key.get_secret_value() if cfg.api_key else "",
        )

    if cfg.provider == "sentence_transformers":
        from app.embeddings.sentence_transformer_embedder import SentenceTransformerEmbedder

        return SentenceTransformerEmbedder(model=cfg.model)

    raise ValueError(f"Unknown embedding provider: {cfg.provider}")


__all__ = ["BaseEmbedder", "get_embedder"]
