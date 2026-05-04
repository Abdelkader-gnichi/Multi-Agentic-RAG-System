"""
Semantic cache backed by Redis + RedisSearch vector index.

Lookup: embed query → ANN search in idx:semantic_cache →
  if cosine_sim > CACHE_SIMILARITY_THRESHOLD → return cached answer
  else → return None (proceed to full RAG pipeline)

Write: embed query → store {query_embedding, answer_text, query_text, model} in Redis hash
"""
from __future__ import annotations

import json
import struct
import time
import uuid
import logging

import numpy as np

from app.cache.client import get_redis
from app.config.settings import settings

logger = logging.getLogger(__name__)

_CACHE_INDEX = "idx:semantic_cache"
_KEY_PREFIX = "cache:vec:"
_DIM = settings.embedding.dimension
_TTL = settings.redis.cache_ttl_seconds
_THRESHOLD = settings.redis.cache_similarity_threshold


def _vec_to_bytes(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)


async def ensure_cache_index() -> None:
    """Create the RedisSearch vector index if it doesn't exist."""
    r = get_redis()
    try:
        await r.execute_command("FT.INFO", _CACHE_INDEX)
    except Exception:
        # Index doesn't exist — create it
        await r.execute_command(
            "FT.CREATE", _CACHE_INDEX,
            "ON", "HASH",
            "PREFIX", "1", _KEY_PREFIX,
            "SCHEMA",
            "query_embedding", "VECTOR", "HNSW", "6",
            "TYPE", "FLOAT32",
            "DIM", str(_DIM),
            "DISTANCE_METRIC", "COSINE",
            "answer_text", "TEXT", "NOSTEM",
            "query_text", "TEXT", "NOSTEM",
            "model_used", "TAG",
            "created_at", "NUMERIC", "SORTABLE",
            "expires_at", "NUMERIC", "SORTABLE",
        )
        logger.info("Created RedisSearch semantic cache index")


async def lookup(query_embedding: list[float]) -> str | None:
    """Return cached answer if a semantically similar query was cached recently."""
    r = get_redis()
    vec_bytes = _vec_to_bytes(query_embedding)
    try:
        results = await r.execute_command(
            "FT.SEARCH", _CACHE_INDEX,
            "*=>[KNN 1 @query_embedding $vec AS score]",
            "PARAMS", "2", "vec", vec_bytes,
            "SORTBY", "score", "ASC",
            "RETURN", "3", "answer_text", "query_text", "score",
            "LIMIT", "0", "1",
            "DIALECT", "2",
        )
        # results format: [total_count, key, [field, value, ...], ...]
        if not results or results[0] == 0:
            return None

        fields = dict(zip(results[2][::2], results[2][1::2]))
        score = float(fields.get(b"score", b"1.0"))
        # score is cosine DISTANCE (0=identical, 2=opposite)
        similarity = 1.0 - score
        if similarity >= _THRESHOLD:
            answer = fields.get(b"answer_text", b"").decode("utf-8")
            logger.debug("Cache HIT — similarity=%.3f", similarity)
            return answer
        logger.debug("Cache MISS — similarity=%.3f < threshold=%.3f", similarity, _THRESHOLD)
    except Exception as exc:
        logger.warning("Semantic cache lookup failed: %s", exc)
    return None


async def store(
    query_embedding: list[float],
    query_text: str,
    answer_text: str,
    model_used: str,
) -> None:
    """Store a query → answer pair in the semantic cache."""
    r = get_redis()
    key = _KEY_PREFIX + str(uuid.uuid4())
    now = int(time.time())
    expires_at = now + _TTL
    try:
        await r.hset(key, mapping={
            "query_embedding": _vec_to_bytes(query_embedding),
            "query_text": query_text,
            "answer_text": answer_text,
            "model_used": model_used,
            "created_at": now,
            "expires_at": expires_at,
        })
        await r.expireat(key, expires_at)
        logger.debug("Semantic cache STORE: key=%s", key)
    except Exception as exc:
        logger.warning("Semantic cache store failed: %s", exc)
