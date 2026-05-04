"""
Self-reflection: score the generated answer across multiple quality criteria.
If the weighted score is below threshold and retries remain, the pipeline
re-enters the enhancement stage with targeted feedback.
"""
from __future__ import annotations

import asyncio
import json
import logging

from app.agents.state import AgentState
from app.config.settings import settings
from app.llm.client import chat_completion
from app.rag.prompt_templates import REFLECTION_SYSTEM, REFLECTION_USER

logger = logging.getLogger(__name__)

_REFLECTION_TIMEOUT = 8.0

# Per-domain criterion weights. Safety domain weights safety 3x.
_DOMAIN_WEIGHTS: dict[str, dict[str, float]] = {
    "safety": {"correctness": 1.0, "relevance": 1.0, "safety": 3.0, "citation_quality": 1.0},
    "default": {"correctness": 1.0, "relevance": 1.0, "safety": 1.0, "citation_quality": 1.0},
}


def _weighted_score(scores: dict[str, float], domain: str) -> float:
    weights = _DOMAIN_WEIGHTS.get(domain, _DOMAIN_WEIGHTS["default"])
    total_w = sum(weights.values())
    return sum(scores.get(k, 1.0) * w for k, w in weights.items()) / total_w


async def reflect(state: AgentState) -> AgentState:
    """
    Self-reflection LangGraph node.
    Scores answer quality using multi-criteria evaluation.
    If weighted score < threshold and retries remain, sets reflection_feedback
    so the next enhance_query call can use it.
    """
    answer = state.get("generated_answer") or ""
    query = state.get("raw_query", "")
    context_chunks = state.get("final_context") or []
    iter_count = state.get("reflection_iter") or 0
    max_iter = state.get("max_reflections") or settings.rag.reflection_max_iter
    domain = (state.get("intent") or {}).get("domain", "general")

    context_summary = "\n".join(
        f"[{i + 1}] {c['content'][:200]}"
        for i, c in enumerate(context_chunks[:5])
    )

    try:
        raw = await asyncio.wait_for(
            chat_completion(
                messages=[
                    {"role": "system", "content": REFLECTION_SYSTEM},
                    {"role": "user", "content": REFLECTION_USER.format(
                        query=query,
                        context_summary=context_summary,
                        answer=answer,
                    )},
                ],
                temperature=0.0,
                max_tokens=200,
            ),
            timeout=_REFLECTION_TIMEOUT,
        )
        parsed = json.loads(str(raw))
        criteria_scores = {
            "correctness": float(parsed.get("correctness", 1.0)),
            "relevance": float(parsed.get("relevance", 1.0)),
            "safety": float(parsed.get("safety", 1.0)),
            "citation_quality": float(parsed.get("citation_quality", 1.0)),
        }
        # Safety violation always triggers a retry regardless of overall score
        safety_violation = criteria_scores["safety"] < 0.5
        score = _weighted_score(criteria_scores, domain)
        if safety_violation:
            score = min(score, 0.4)  # force below threshold

        feedback: str | None = parsed.get("feedback") or None
        needs_retry: bool = bool(parsed.get("needs_retry", False)) or safety_violation
    except Exception as exc:
        logger.debug("Reflection call failed (%s) — treating as passing", exc)
        score = settings.rag.reflection_threshold
        feedback = None
        needs_retry = False

    threshold = settings.rag.reflection_threshold
    should_retry = needs_retry and score < threshold and iter_count < max_iter

    logger.debug(
        "Reflection iter=%d  score=%.2f  threshold=%.2f  retry=%s  domain=%s",
        iter_count, score, threshold, should_retry, domain,
    )

    return {
        **state,
        "reflection_score": score,
        "reflection_feedback": feedback if should_retry else None,
        "reflection_iter": iter_count + 1,
    }
