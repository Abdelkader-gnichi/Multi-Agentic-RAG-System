from __future__ import annotations

import asyncio
from functools import lru_cache

import openai

from app.embeddings.base import BaseEmbedder


class OpenAIEmbedder(BaseEmbedder):
    def __init__(
        self,
        model: str = "text-embedding-3-large",
        api_key: str | None = None,
        base_url: str | None = None,
        dim: int = 3072,
    ) -> None:
        self._model = model
        self._dim = dim
        self._client = openai.AsyncOpenAI(
            api_key=api_key,
            base_url=base_url or None,
        )

    @property
    def dimension(self) -> int:
        return self._dim

    async def embed_query(self, text: str) -> list[float]:
        response = await self._client.embeddings.create(
            model=self._model,
            input=text,
        )
        return response.data[0].embedding

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        # OpenAI supports batching up to 2048 inputs
        response = await self._client.embeddings.create(
            model=self._model,
            input=texts,
        )
        return [item.embedding for item in sorted(response.data, key=lambda x: x.index)]
