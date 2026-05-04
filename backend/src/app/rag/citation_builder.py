"""
Citation extraction: parse [N] markers from the generated answer,
map each to its source chunk, and locate the best-matching text span.
"""
from __future__ import annotations

import logging
import re

from app.agents.state import AgentState, Citation, RetrievedChunk

logger = logging.getLogger(__name__)

_CITE_RE = re.compile(r"\[(\d+)\]")
_SPAN_MAX_CHARS = 250


def _best_span(
    text: str,
    query: str,
    max_chars: int = _SPAN_MAX_CHARS,
) -> tuple[str, int | None, int | None]:
    """
    Slide a window of `max_chars` over `text` and return the window that
    contains the highest count of significant query keywords.
    Falls back to the start of the text.
    """
    if not text:
        return "", None, None

    keywords = [w.lower().strip(".,;:!?\"'") for w in query.split() if len(w) > 3]
    if not keywords or len(text) <= max_chars:
        return text[:max_chars], 0, min(len(text), max_chars)

    best_start, best_hits = 0, 0
    for i in range(0, len(text) - max_chars + 1, 20):
        window = text[i : i + max_chars].lower()
        hits = sum(1 for kw in keywords if kw in window)
        if hits > best_hits:
            best_hits, best_start = hits, i

    end = best_start + max_chars
    return text[best_start:end], best_start, end


async def build_citations(state: AgentState) -> AgentState:
    """
    Citation builder LangGraph node.
    Extracts [N] markers from the answer, maps 1-indexed N to final_context[N-1],
    and extracts a representative span from the source chunk content.
    """
    answer = state.get("generated_answer") or ""
    context = state.get("final_context") or []
    query = state.get("raw_query", "")

    cited_indices = sorted(set(int(m) for m in _CITE_RE.findall(answer)))

    citations: list[Citation] = []
    for idx in cited_indices:
        chunk_pos = idx - 1  # [1]-indexed in the prompt
        if 0 <= chunk_pos < len(context):
            chunk: RetrievedChunk = context[chunk_pos]
            span_text, span_start, span_end = _best_span(chunk["content"], query)
            citations.append(
                Citation(
                    index=idx,
                    chunk_id=chunk["chunk_id"],
                    document_title=chunk.get("document_title") or "",
                    span_text=span_text,
                    span_start=span_start,
                    span_end=span_end,
                )
            )
        else:
            logger.debug("[%d] out of range (context size %d) — skipped", idx, len(context))

    return {**state, "citations": citations}
