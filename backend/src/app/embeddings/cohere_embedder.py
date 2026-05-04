from __future__ import annotations

import httpx

from app.embeddings.base import BaseEmbedder

_COHERE_EMBED_URL = "https://api.cohere.ai/v1/embed"

# Model → dimension mapping
_MODEL_DIMS: dict[str, int] = {
    "embed-english-v3.0": 1024,
    "embed-multilingual-v3.0": 1024,
    "embed-english-light-v3.0": 384,
}


class CohereEmbedder(BaseEmbedder):
    def __init__(
        self,
        model: str = "embed-english-v3.0",
        api_key: str = "",
    ) -> None:
        self._model = model
        self._api_key = api_key
        self._dim = _MODEL_DIMS.get(model, 1024)

    @property
    def dimension(self) -> int:
        return self._dim

    async def embed_query(self, text: str) -> list[float]:
        results = await self.embed_documents([text])
        return results[0]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        async with httpx.AsyncClient() as client:
            response = await client.post(
                _COHERE_EMBED_URL,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self._model,
                    "texts": texts,
                    "input_type": "search_document",
                },
                timeout=30,
            )
            response.raise_for_status()
            return response.json()["embeddings"]
