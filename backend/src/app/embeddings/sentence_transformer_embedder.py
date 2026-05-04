from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor

from app.embeddings.base import BaseEmbedder

_executor = ThreadPoolExecutor(max_workers=2)


class SentenceTransformerEmbedder(BaseEmbedder):
    def __init__(self, model: str = "intfloat/e5-large-v2") -> None:
        # Lazy import to avoid loading torch at startup if not configured
        from sentence_transformers import SentenceTransformer  # type: ignore[import]

        self._model_name = model
        self._st = SentenceTransformer(model)
        self._dim = self._st.get_sentence_embedding_dimension() or 1024

    @property
    def dimension(self) -> int:
        return self._dim

    async def embed_query(self, text: str) -> list[float]:
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            _executor,
            lambda: self._st.encode([text], normalize_embeddings=True)[0].tolist(),
        )
        return result

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            _executor,
            lambda: self._st.encode(texts, normalize_embeddings=True).tolist(),
        )
        return result
