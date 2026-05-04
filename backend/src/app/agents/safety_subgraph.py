"""
Safety specialist subgraph — factory safety, PPE, emergency procedures.
Switches to the safety-optimised LLM model for urgent queries.
"""
from __future__ import annotations

from app.agents.state import AgentState
from app.config.settings import settings

_SAFETY_HEADER = (
    "⚠ SAFETY CRITICAL RESPONSE — Prioritise immediate safety above all else. "
    "Provide clear, actionable steps. "
)

_EMERGENCY_FOOTER = (
    "\n\n---\n**Emergency contacts:** "
    "Safety Hotline: 555-SAFE (555-7233) | "
    "Emergency Services: 112 | "
    "First Aid Station: Factory Level 1, Gate B"
)


async def _pre_process(state: AgentState) -> AgentState:
    intent = state.get("intent") or {}
    if intent.get("is_urgent"):
        augmented = _SAFETY_HEADER + (state.get("raw_query") or "")
        return {**state, "raw_query": augmented, "llm_model_override": settings.llm.safety_model}
    return state


async def _post_process(state: AgentState) -> AgentState:
    intent = state.get("intent") or {}
    if not intent.get("is_urgent"):
        return state
    answer = state.get("generated_answer") or ""
    patched = answer + _EMERGENCY_FOOTER
    return {**state, "generated_answer": patched, "final_response": patched}


def get_safety_subgraph():
    from app.agents.base_subgraph import build_specialist_subgraph
    return build_specialist_subgraph(_pre_process, _post_process)


_SUBGRAPH = None


def _get_subgraph():
    global _SUBGRAPH
    if _SUBGRAPH is None:
        _SUBGRAPH = get_safety_subgraph()
    return _SUBGRAPH


async def run(state: AgentState) -> AgentState:
    return await _get_subgraph().ainvoke(state)
