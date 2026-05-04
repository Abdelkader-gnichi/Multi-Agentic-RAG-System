"""
Factory that builds a reusable domain specialist subgraph.

Graph topology:
    pre_process → rag_pipeline → post_process → END

The shared RAG pipeline is the core; pre/post nodes add domain-specific
query augmentation and response formatting around it.
"""
from __future__ import annotations

from collections.abc import Awaitable, Callable

from langgraph.graph import END, StateGraph

from app.agents.state import AgentState


async def _rag_node(state: AgentState) -> AgentState:
    from app.rag.pipeline import run_rag_pipeline
    return await run_rag_pipeline(state)


def build_specialist_subgraph(
    pre_node_fn: Callable[[AgentState], Awaitable[AgentState]],
    post_node_fn: Callable[[AgentState], Awaitable[AgentState]],
):
    """Return a compiled LangGraph subgraph for a single specialist domain."""
    graph = StateGraph(AgentState)
    graph.add_node("pre_process", pre_node_fn)
    graph.add_node("rag_pipeline", _rag_node)
    graph.add_node("post_process", post_node_fn)
    graph.set_entry_point("pre_process")
    graph.add_edge("pre_process", "rag_pipeline")
    graph.add_edge("rag_pipeline", "post_process")
    graph.add_edge("post_process", END)
    return graph.compile()
