from __future__ import annotations

from app.config.settings import settings
from app.search.client import get_es_client

INDEX_NAME = settings.elasticsearch.index_name


async def bm25_search(
    query_text: str,
    top_k: int = 20,
    department: str | None = None,
    boost_terms: list[str] | None = None,
) -> list[dict]:
    """
    BM25 search over chunk content.
    Returns list of {chunk_id, score, content, document_id, department}.
    """
    client = get_es_client()

    must_clause: dict = {
        "match": {
            "content": {
                "query": query_text,
                "analyzer": "english_technical_search",
            }
        }
    }

    should_clauses = []
    if boost_terms:
        should_clauses.append({
            "match": {
                "content": {
                    "query": " ".join(boost_terms),
                    "boost": 0.5,
                }
            }
        })

    filter_clauses = []
    if department:
        filter_clauses.append({
            "bool": {
                "should": [
                    {"term": {"department": department}},
                    {"term": {"department": "global"}},
                ]
            }
        })

    query_body: dict = {
        "query": {
            "bool": {
                "must": must_clause,
                "should": should_clauses,
                "filter": filter_clauses,
            }
        },
        "size": top_k,
        "highlight": {
            "fields": {"content": {"number_of_fragments": 2, "fragment_size": 150}}
        },
    }

    response = await client.search(index=INDEX_NAME, body=query_body)

    results = []
    for hit in response["hits"]["hits"]:
        source = hit["_source"]
        results.append({
            "chunk_id": source["chunk_id"],
            "document_id": source["document_id"],
            "content": source["content"],
            "department": source.get("department"),
            "score": hit["_score"],
            "highlight": hit.get("highlight", {}).get("content", []),
        })
    return results
