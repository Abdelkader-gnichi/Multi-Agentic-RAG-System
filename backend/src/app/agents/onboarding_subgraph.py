"""
Onboarding specialist subgraph — new employee onboarding, department procedures.
Injects department context into queries and adds a next-steps checklist.
"""
from __future__ import annotations

from app.agents.state import AgentState

_ONBOARDING_KEYWORDS = frozenset([
    "onboarding", "first day", "new employee", "getting started",
    "how to start", "join", "orientation", "welcome",
])

_CHECKLIST_SUFFIX = """

---
**Onboarding next steps checklist:**
- [ ] Complete IT account setup and receive credentials
- [ ] Review the company handbook and safety policy
- [ ] Meet your team lead and direct colleagues
- [ ] Complete mandatory compliance training (HR will schedule)
- [ ] Set up your workstation and required software
- [ ] Review department-specific procedures with your supervisor
"""


async def _pre_process(state: AgentState) -> AgentState:
    query = state.get("raw_query") or ""
    profile = state.get("user_profile") or {}
    department = profile.get("department", "")
    if department:
        augmented = f"[Department: {department}] {query}"
        return {**state, "raw_query": augmented}
    return state


async def _post_process(state: AgentState) -> AgentState:
    query = (state.get("raw_query") or "").lower()
    answer = state.get("generated_answer") or ""
    if any(kw in query for kw in _ONBOARDING_KEYWORDS):
        patched = answer + _CHECKLIST_SUFFIX
        return {**state, "generated_answer": patched, "final_response": patched}
    return state


def get_onboarding_subgraph():
    from app.agents.base_subgraph import build_specialist_subgraph
    return build_specialist_subgraph(_pre_process, _post_process)


_SUBGRAPH = None


def _get_subgraph():
    global _SUBGRAPH
    if _SUBGRAPH is None:
        _SUBGRAPH = get_onboarding_subgraph()
    return _SUBGRAPH


async def run(state: AgentState) -> AgentState:
    return await _get_subgraph().ainvoke(state)
