"""
Supervisor graph: classifies intent and routes to specialist subgraphs.
Each specialist subgraph sets the domain context then delegates to the shared RAG pipeline.
"""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from datetime import datetime, timezone

from langgraph.graph import END, StateGraph

from app.agents.state import AgentState, IntentClassification
from app.config.settings import settings
from app.llm.client import chat_completion

logger = logging.getLogger(__name__)

# ── Intent classifier node ─────────────────────────────────────────────────

_INTENT_SYSTEM = """Classify the user query into one of these domains:
- hr: working hours, leave/vacation, HR policies, benefits, company culture, employee information
- safety: factory safety, PPE, emergency procedures, incidents, lockout/tagout
- maintenance: machine failures, repair procedures, spare parts, equipment
- onboarding: new employee onboarding, department procedures, first steps
- action: user explicitly asks to PERFORM an action right now — send/write an email, book/request leave, schedule/set up a meeting, report a failure. ONLY use this when the user wants to DO something, NOT when asking for information.
- general: anything else, including questions asking for facts, names, contacts, or explanations

Examples:
  "send an email to john@example.com" → action (action_type: email)
  "book leave for next week" → action (action_type: book_off)
  "what is the vacation policy?" → hr
  "get me his email address" → hr (information request, NOT action)
  "who is the safety officer?" → general

Return a JSON object with these exact fields:
{
  "domain": "<one of the domains above>",
  "confidence": <float 0.0-1.0>,
  "is_urgent": <true/false — true only for safety emergencies>,
  "action_type": "<email|book_off|schedule_meeting|report_failure|null>"
}
Return ONLY the JSON, no explanation."""


async def intent_classifier(state: AgentState) -> AgentState:
    import json

    query = state.get("raw_query", "")
    try:
        result = await chat_completion(
            messages=[
                {"role": "system", "content": _INTENT_SYSTEM},
                {"role": "user", "content": query},
            ],
            temperature=0.0,
            max_tokens=100,
        )
        parsed = json.loads(str(result))
        intent: IntentClassification = {
            "domain": parsed.get("domain", "general"),
            "confidence": float(parsed.get("confidence", 0.5)),
            "is_urgent": bool(parsed.get("is_urgent", False)),
            "action_type": parsed.get("action_type"),
        }
    except Exception as exc:
        logger.warning("Intent classification failed: %s — defaulting to general", exc)
        intent = {"domain": "general", "confidence": 0.5, "is_urgent": False, "action_type": None}
        state.setdefault("fallback_chain", []).append("intent_classification_skip")

    return {**state, "intent": intent}


# ── Specialist agents — delegate to domain subgraphs ─────────────────────────

async def hr_agent(state: AgentState) -> AgentState:
    from app.agents.hr_subgraph import run as _run
    return await _run({**state, "current_agent": "hr"})


async def safety_agent(state: AgentState) -> AgentState:
    from app.agents.safety_subgraph import run as _run
    return await _run({**state, "current_agent": "safety"})


async def maintenance_agent(state: AgentState) -> AgentState:
    from app.agents.maintenance_subgraph import run as _run
    return await _run({**state, "current_agent": "maintenance"})


async def onboarding_agent(state: AgentState) -> AgentState:
    from app.agents.onboarding_subgraph import run as _run
    return await _run({**state, "current_agent": "onboarding"})


async def general_agent(state: AgentState) -> AgentState:
    from app.rag.pipeline import run_rag_pipeline
    return await run_rag_pipeline({**state, "current_agent": "general"})


async def action_agent(state: AgentState) -> AgentState:
    """Use LLM tool calling to extract action parameters and execute the action."""
    import json
    import time

    import litellm
    from langchain_core.utils.function_calling import convert_to_openai_tool

    from app.actions.audit_logger import log_action
    from app.actions.tool_definitions import TOOL_MAP, TOOLS

    query = state.get("raw_query", "")
    user_id = state.get("user_id", "")
    session_id = state.get("session_id", "")

    oai_tools = [convert_to_openai_tool(t) for t in TOOLS]
    start_ms = int(time.monotonic() * 1000)

    try:
        response = await litellm.acompletion(
            model=settings.llm.default_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You help company employees perform actions. "
                        "Call the appropriate tool with the parameters extracted from the user message. "
                        f"Always set user_id = '{user_id}'."
                    ),
                },
                {"role": "user", "content": query},
            ],
            tools=oai_tools,
            tool_choice="auto",
            api_base=settings.llm.base_url,
            api_key=settings.llm.openrouter_api_key_str,
            timeout=settings.llm.timeout,
        )

        msg = response.choices[0].message
        tool_calls = getattr(msg, "tool_calls", None) or []

        if not tool_calls:
            return {
                **state,
                "action_result": {"success": False, "message": "Could not determine the action from your request."},
                "final_response": "I couldn't determine what action you'd like me to perform. Please be more specific.",
            }

        tc = tool_calls[0]
        tool_name = tc.function.name
        args = json.loads(tc.function.arguments)
        args["user_id"] = user_id  # always enforce authenticated user
        args.setdefault("session_id", session_id)

        tool = TOOL_MAP.get(tool_name)
        if tool is None:
            return {
                **state,
                "action_result": {"success": False, "message": f"Unknown tool: {tool_name}"},
                "final_response": f"Unknown action requested: {tool_name}",
            }

        result_dict = await tool.ainvoke(args)
        latency_ms = int(time.monotonic() * 1000) - start_ms

        await log_action(
            user_id=user_id,
            action_type=tool_name,
            action_payload={k: v for k, v in args.items() if k != "user_id"},
            status="success" if result_dict.get("success") else "failure",
            result_summary=result_dict.get("message"),
            latency_ms=latency_ms,
            session_id=session_id,
        )

        return {
            **state,
            "action_result": {
                "success": result_dict.get("success", False),
                "message": result_dict.get("message", ""),
                "reference_id": result_dict.get("reference_id"),
                "timestamp": datetime.now(tz=timezone.utc).isoformat(),
            },
            "final_response": result_dict.get("message", "Action completed."),
        }

    except Exception as exc:
        latency_ms = int(time.monotonic() * 1000) - start_ms
        logger.error("Action execution failed: %s", exc)
        try:
            await log_action(
                user_id=user_id,
                action_type="unknown",
                action_payload={"query": query},
                status="error",
                error_detail=str(exc),
                latency_ms=latency_ms,
                session_id=session_id,
            )
        except Exception:
            pass
        return {
            **state,
            "action_result": {"success": False, "message": str(exc)},
            "final_response": f"Action failed: {exc}",
        }
# ── Response formatter ────────────────────────────────────────────────────

async def response_formatter(state: AgentState) -> AgentState:
    answer = state.get("generated_answer") or state.get("final_response") or ""
    return {**state, "final_response": answer}


# ── Routing logic ─────────────────────────────────────────────────────────

def _route(state: AgentState) -> str:
    if state.get("terminal_error"):
        return "error_handler"
    domain = (state.get("intent") or {}).get("domain", "general")
    route_map = {
        "hr": "hr_agent",
        "safety": "safety_agent",
        "maintenance": "maintenance_agent",
        "onboarding": "onboarding_agent",
        "action": "action_agent",
    }
    return route_map.get(domain, "general_agent")


async def error_handler(state: AgentState) -> AgentState:
    return {**state, "final_response": "I encountered an error processing your request. Please try again or contact support."}


# ── Build the graph ───────────────────────────────────────────────────────

def build_supervisor_graph() -> object:
    graph = StateGraph(AgentState)

    graph.add_node("intent_classifier", intent_classifier)
    graph.add_node("hr_agent", hr_agent)
    graph.add_node("safety_agent", safety_agent)
    graph.add_node("maintenance_agent", maintenance_agent)
    graph.add_node("onboarding_agent", onboarding_agent)
    graph.add_node("action_agent", action_agent)
    graph.add_node("general_agent", general_agent)
    graph.add_node("response_formatter", response_formatter)
    graph.add_node("error_handler", error_handler)

    graph.set_entry_point("intent_classifier")

    graph.add_conditional_edges(
        "intent_classifier",
        _route,
        {
            "hr_agent": "hr_agent",
            "safety_agent": "safety_agent",
            "maintenance_agent": "maintenance_agent",
            "onboarding_agent": "onboarding_agent",
            "action_agent": "action_agent",
            "general_agent": "general_agent",
            "error_handler": "error_handler",
        },
    )

    for node in ["hr_agent", "safety_agent", "maintenance_agent",
                 "onboarding_agent", "action_agent", "general_agent"]:
        graph.add_edge(node, "response_formatter")

    graph.add_edge("response_formatter", END)
    graph.add_edge("error_handler", END)

    return graph.compile()


# Compiled graph singleton
_graph = None


def _get_graph():
    global _graph
    if _graph is None:
        _graph = build_supervisor_graph()
    return _graph


async def run_agent(
    query: str,
    session_id: str,
    user_id: str,
    role: str,
    department: str | None,
) -> AgentState:
    from app.cache.session_store import get_history

    history = await get_history(user_id, session_id, last_n=20)
    initial_state: AgentState = {
        "session_id": session_id,
        "user_id": user_id,
        "user_profile": {"user_id": user_id, "role": role, "department": department or ""},
        "raw_query": query,
        "conversation_history": history,
        "errors": [],
        "fallback_chain": [],
        "terminal_error": False,
        "reflection_iter": 0,
        "max_reflections": settings.rag.reflection_max_iter,
        "citations": [],
        "pending_actions": [],
        "cache_hit": False,
    }
    graph = _get_graph()
    result = await graph.ainvoke(initial_state)

    # Persist conversation turn
    from app.cache.session_store import append_turn
    await append_turn(user_id, session_id, "user", query)
    await append_turn(user_id, session_id, "assistant", result.get("final_response", ""))

    return result


async def stream_agent(
    query: str,
    session_id: str,
    user_id: str,
    role: str,
    department: str | None,
) -> AsyncIterator[str | dict]:
    """
    Streaming version.
    Yields str tokens interleaved with dict progress events:
      {"event": "status", "stage": "retrieving"|"generating"}
      {"event": "metadata", "citations": [...], "cache_hit": bool}
    Conversation history is persisted after streaming finishes.
    """
    from app.cache.session_store import append_turn, get_history
    from app.rag.generator import stream_generate
    from app.rag.pipeline import (
        cache_lookup_node,
        cache_write_node,
    )
    from app.rag.citation_builder import build_citations
    from app.rag.context_optimizer import select_context
    from app.rag.fusion import fuse_and_rank
    from app.rag.hybrid_retriever import hybrid_retrieve
    from app.rag.query_enhancer import enhance_query
    from app.rag.reranker import rerank
    from app.rag.self_reflector import reflect

    history = await get_history(user_id, session_id, last_n=20)
    intent_state: AgentState = {
        "session_id": session_id,
        "user_id": user_id,
        "user_profile": {"user_id": user_id, "role": role, "department": department or ""},
        "raw_query": query,
        "conversation_history": history,
        "errors": [],
        "fallback_chain": [],
        "terminal_error": False,
        "reflection_iter": 0,
        "max_reflections": settings.rag.reflection_max_iter,
        "citations": [],
        "pending_actions": [],
        "cache_hit": False,
    }
    state = await intent_classifier(intent_state)

    # Route action intents directly — no RAG needed, tools handle everything
    domain = (state.get("intent") or {}).get("domain", "general")
    if domain == "action":
        yield {"event": "status", "stage": "acting"}
        state = await action_agent(state)
        answer = state.get("final_response", "Action could not be completed.")
        yield answer
        yield {"event": "metadata", "citations": [], "cache_hit": False}
        await append_turn(user_id, session_id, "user", query)
        await append_turn(user_id, session_id, "assistant", answer)
        return

    # Cache check — if hit, stream the cached answer immediately
    state = await cache_lookup_node(state)
    if state.get("cache_hit"):
        answer = state.get("final_response") or ""
        yield {"event": "metadata", "citations": [], "cache_hit": True}
        yield answer
        await append_turn(user_id, session_id, "user", query)
        await append_turn(user_id, session_id, "assistant", answer)
        return

    yield {"event": "status", "stage": "retrieving"}

    max_iter = settings.rag.reflection_max_iter
    for _iter in range(max_iter + 1):
        state = await enhance_query(state)
        state = await hybrid_retrieve(state)
        state = await fuse_and_rank(state)
        state = await rerank(state)
        state = await select_context(state)

        if _iter == 0:
            yield {"event": "status", "stage": "generating"}

        full_answer_parts: list[str] = []
        async for token in stream_generate(state):
            full_answer_parts.append(token)
            yield token

        full_answer = "".join(full_answer_parts)
        state = {**state, "generated_answer": full_answer, "final_response": full_answer}

        state = await reflect(state)
        score = state.get("reflection_score") or 1.0
        if score >= settings.rag.reflection_threshold:
            break

    state = await build_citations(state)
    state = await cache_write_node(state)

    citations_out = []
    for c in state.get("citations", []):
        if hasattr(c, "model_dump"):
            citations_out.append(c.model_dump())
        elif hasattr(c, "dict"):
            citations_out.append(c.dict())
        elif isinstance(c, dict):
            citations_out.append(c)
    yield {"event": "metadata", "citations": citations_out, "cache_hit": False}

    await append_turn(user_id, session_id, "user", query)
    await append_turn(user_id, session_id, "assistant", state.get("final_response", ""))
