from __future__ import annotations

import logging

from elasticsearch import AsyncElasticsearch

from app.config.settings import settings
from app.search.client import get_es_client

logger = logging.getLogger(__name__)

INDEX_NAME = settings.elasticsearch.index_name

_INDEX_MAPPING: dict = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "analysis": {
            "filter": {
                "english_stop": {"type": "stop", "stopwords": "_english_"},
                "english_stemmer": {"type": "stemmer", "language": "english"},
                "english_possessive_stemmer": {
                    "type": "stemmer",
                    "language": "possessive_english",
                },
                "technical_synonym": {
                    "type": "synonym_graph",
                    "synonyms_path": "analysis/technical_synonyms.txt",
                    "updateable": True,
                },
            },
            "analyzer": {
                "english_technical": {
                    "tokenizer": "standard",
                    "filter": [
                        "english_possessive_stemmer",
                        "lowercase",
                        "english_stop",
                        "english_stemmer",
                    ],
                },
                "english_technical_search": {
                    "tokenizer": "standard",
                    "filter": [
                        "english_possessive_stemmer",
                        "lowercase",
                        "technical_synonym",
                        "english_stop",
                        "english_stemmer",
                    ],
                },
            },
        },
    },
    "mappings": {
        "dynamic": "strict",
        "properties": {
            "chunk_id": {"type": "keyword"},
            "document_id": {"type": "keyword"},
            "content": {
                "type": "text",
                "analyzer": "english_technical",
                "search_analyzer": "english_technical_search",
                "index_options": "positions",
                "term_vector": "with_positions_offsets",
            },
            "title": {
                "type": "text",
                "analyzer": "english_technical",
                "search_analyzer": "english_technical_search",
                "fields": {"keyword": {"type": "keyword", "ignore_above": 512}},
            },
            "summary": {
                "type": "text",
                "analyzer": "english_technical",
                "search_analyzer": "english_technical_search",
            },
            "keyword_tags": {"type": "keyword"},
            "department": {"type": "keyword"},
            "file_type": {"type": "keyword"},
            "chunk_index": {"type": "integer"},
            "token_count": {"type": "integer"},
            "language": {"type": "keyword"},
            "created_at": {"type": "date"},
        },
    },
}


async def ensure_index_exists() -> None:
    """Create the chunks index with the full mapping if it doesn't already exist."""
    client = get_es_client()
    exists = await client.indices.exists(index=INDEX_NAME)
    if not exists:
        await client.indices.create(index=INDEX_NAME, body=_INDEX_MAPPING)
        logger.info("Created Elasticsearch index: %s", INDEX_NAME)
    else:
        logger.debug("Elasticsearch index already exists: %s", INDEX_NAME)


async def index_chunk(
    chunk_id: str,
    document_id: str,
    content: str,
    title: str | None,
    summary: str | None,
    keyword_tags: list[str],
    department: str | None,
    file_type: str,
    chunk_index: int,
    token_count: int,
    created_at: str,
) -> str:
    """Index a single chunk. Returns the ES document ID."""
    client = get_es_client()
    body = {
        "chunk_id": chunk_id,
        "document_id": document_id,
        "content": content,
        "title": title or "",
        "summary": summary or "",
        "keyword_tags": keyword_tags,
        "department": department or "global",
        "file_type": file_type,
        "chunk_index": chunk_index,
        "token_count": token_count,
        "language": "en",
        "created_at": created_at,
    }
    response = await client.index(index=INDEX_NAME, id=chunk_id, document=body)
    return response["_id"]


async def bulk_index_chunks(chunks: list[dict]) -> int:
    """Bulk index a list of chunk dicts. Returns count of indexed documents."""
    if not chunks:
        return 0
    client = get_es_client()
    actions = [{"index": {"_index": INDEX_NAME, "_id": c["chunk_id"]}} for c in chunks]
    # Interleave action and source
    body: list = []
    for action, chunk in zip(actions, chunks):
        body.append(action)
        body.append(chunk)

    response = await client.bulk(body=body)
    errors = [item for item in response["items"] if "error" in item.get("index", {})]
    if errors:
        logger.warning("ES bulk index had %d errors", len(errors))
    return len(chunks) - len(errors)


async def delete_document_chunks(document_id: str) -> int:
    """Delete all ES documents for a given document_id. Returns deleted count."""
    client = get_es_client()
    response = await client.delete_by_query(
        index=INDEX_NAME,
        body={"query": {"term": {"document_id": document_id}}},
    )
    return response.get("deleted", 0)
