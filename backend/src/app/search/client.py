from __future__ import annotations

from functools import lru_cache

from elasticsearch import AsyncElasticsearch

from app.config.settings import settings


@lru_cache(maxsize=1)
def get_es_client() -> AsyncElasticsearch:
    return AsyncElasticsearch(
        hosts=[settings.elasticsearch.url],
        request_timeout=settings.elasticsearch.timeout,
        retry_on_timeout=True,
        max_retries=2,
    )


async def close_es_client() -> None:
    client = get_es_client()
    await client.close()
