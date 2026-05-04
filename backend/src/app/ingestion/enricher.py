"""
Parallel LLM enrichment for each chunk:
  1. Keyword extraction
  2. 1-2 sentence summary
  3. Section title inference
"""
from __future__ import annotations

import asyncio
import logging

from app.llm.client import chat_completion

logger = logging.getLogger(__name__)

_KEYWORD_PROMPT = (
    "Extract 5-10 keywords and keyphrases from this text, "
    "emphasizing domain-specific terminology. "
    "Return only a comma-separated list, nothing else.\n\nText:\n{text}"
)

_SUMMARY_PROMPT = (
    "Summarize this passage in 1-2 sentences, preserving key facts and terminology.\n\nText:\n{text}"
)

_TITLE_PROMPT = (
    "What section or topic heading best describes this passage? "
    "Return only the heading (5-10 words max).\n\nText:\n{text}"
)


async def _extract_keywords(text: str) -> list[str]:
    try:
        result = await chat_completion(
            messages=[{"role": "user", "content": _KEYWORD_PROMPT.format(text=text[:1500])}],
            temperature=0.0,
            max_tokens=150,
        )
        return [kw.strip() for kw in str(result).split(",") if kw.strip()]
    except Exception as exc:
        logger.warning("Keyword extraction failed: %s", exc)
        return []


async def _generate_summary(text: str) -> str:
    try:
        result = await chat_completion(
            messages=[{"role": "user", "content": _SUMMARY_PROMPT.format(text=text[:2000])}],
            temperature=0.0,
            max_tokens=200,
        )
        return str(result).strip()
    except Exception as exc:
        logger.warning("Summary generation failed: %s", exc)
        return ""


async def _infer_title(text: str) -> str:
    try:
        result = await chat_completion(
            messages=[{"role": "user", "content": _TITLE_PROMPT.format(text=text[:1000])}],
            temperature=0.0,
            max_tokens=50,
        )
        return str(result).strip()
    except Exception as exc:
        logger.warning("Title inference failed: %s", exc)
        return ""


async def enrich_chunk(chunk_content: str) -> dict:
    """Run all 3 enrichment tasks in parallel. Returns {keywords, summary, title}."""
    keywords, summary, title = await asyncio.gather(
        _extract_keywords(chunk_content),
        _generate_summary(chunk_content),
        _infer_title(chunk_content),
    )
    return {"keywords": keywords, "summary": summary, "title": title}


async def enrich_chunks_batch(
    chunk_contents: list[str],
    batch_size: int = 10,
) -> list[dict]:
    """Process chunks in batches to stay within rate limits."""
    results = []
    for i in range(0, len(chunk_contents), batch_size):
        batch = chunk_contents[i : i + batch_size]
        batch_results = await asyncio.gather(*[enrich_chunk(c) for c in batch])
        results.extend(batch_results)
    return results
