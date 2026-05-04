"""HR specialist subgraph — leave/vacation, HR policies, working hours."""
from __future__ import annotations

from app.agents.state import AgentState

_ACTION_KEYWORDS = frozenset(["book", "request", "apply", "submit", "cancel", "check balance"])


async def _pre_process(state: AgentState) -> AgentState:
    query = (state.get("raw_query") or "").lower()
    is_action = any(kw in query for kw in _ACTION_KEYWORDS)
    if is_action:
        return {**state, "action_required": True}
    return state


async def _post_process(state: AgentState) -> AgentState:
    answer = state.get("generated_answer") or ""
    lower = answer.lower()
    if any(kw in lower for kw in ("book leave", "submit request", "apply for leave")):
        suffix = (
            "\n\n> **Tip:** You can book leave directly — just say "
            "'book leave from <start_date> to <end_date>'."
        )
        return {**state, "generated_answer": answer + suffix, "final_response": answer + suffix}
    return state


def get_hr_subgraph():
    from app.agents.base_subgraph import build_specialist_subgraph
    return build_specialist_subgraph(_pre_process, _post_process)


_SUBGRAPH = None


def _get_subgraph():
    global _SUBGRAPH
    if _SUBGRAPH is None:
        _SUBGRAPH = get_hr_subgraph()
    return _SUBGRAPH


async def run(state: AgentState) -> AgentState:
    return await _get_subgraph().ainvoke(state)
