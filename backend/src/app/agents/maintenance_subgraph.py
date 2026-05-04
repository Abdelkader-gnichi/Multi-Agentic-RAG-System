"""
Maintenance specialist subgraph — machine failures, repair procedures, spare parts.
Extracts machine IDs and error codes, routes to action if failure is detected.
"""
from __future__ import annotations

import re

from app.agents.state import AgentState

_MACHINE_ID_RE = re.compile(r"\b(machine|equipment|unit|pump|motor|conveyor)[\s\-#]*([\w\d\-]+)\b", re.I)
_ERROR_CODE_RE = re.compile(r"\b(error|fault|code|ERR|E\d{3,6}|F\d{3,6})[\s:]*([A-Z0-9\-]+)\b", re.I)
_FAILURE_KEYWORDS = frozenset(["broken", "failure", "fault", "not working", "stopped", "malfunction", "report"])


async def _pre_process(state: AgentState) -> AgentState:
    query = state.get("raw_query") or ""
    machine_ids = [m.group(0) for m in _MACHINE_ID_RE.finditer(query)]
    error_codes = [m.group(0) for m in _ERROR_CODE_RE.finditer(query)]
    machine_context = {
        "machine_ids": machine_ids,
        "error_codes": error_codes,
        "raw": query,
    }
    augmented = query
    if machine_ids:
        augmented = f"[Machines: {', '.join(machine_ids)}] {query}"
    return {**state, "machine_context": machine_context, "raw_query": augmented}


async def _post_process(state: AgentState) -> AgentState:
    query = (state.get("raw_query") or "").lower()
    answer = state.get("generated_answer") or ""
    machine_ctx = state.get("machine_context") or {}

    failure_detected = any(kw in query for kw in _FAILURE_KEYWORDS)
    if failure_detected and machine_ctx.get("machine_ids"):
        machine_id = machine_ctx["machine_ids"][0]
        suffix = (
            f"\n\n> **Action available:** To formally report this failure, say "
            f"'report failure for machine {machine_id}' and I will file a maintenance ticket."
        )
        patched = answer + suffix
        return {
            **state,
            "action_required": True,
            "generated_answer": patched,
            "final_response": patched,
        }
    return state


def get_maintenance_subgraph():
    from app.agents.base_subgraph import build_specialist_subgraph
    return build_specialist_subgraph(_pre_process, _post_process)


_SUBGRAPH = None


def _get_subgraph():
    global _SUBGRAPH
    if _SUBGRAPH is None:
        _SUBGRAPH = get_maintenance_subgraph()
    return _SUBGRAPH


async def run(state: AgentState) -> AgentState:
    return await _get_subgraph().ainvoke(state)
