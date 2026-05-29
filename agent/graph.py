"""LangGraph agent — RAG FIAP."""
from typing import TypedDict, Any

from langgraph.graph import StateGraph, END

from agent.nodes.input_guard import input_guard
from agent.nodes.scope_check import scope_check
from agent.nodes.rerank import rerank
from agent.nodes.generate import generate
from agent.nodes.output_guard import output_guard
from storage.retriever import retrieve


# ── State ────────────────────────────────────────────────────────────────────

class AgentState(TypedDict, total=False):
    question: str
    blocked_by: str | None
    block_reason: str
    retrieved_chunks: list
    in_scope: bool
    top_score: float
    reranked_chunks: list
    answer: str
    generate_attempts: int
    output_guard_ok: bool
    output_guard_reason: str


# ── Node wrappers ─────────────────────────────────────────────────────────────

def _retrieve(state: AgentState) -> AgentState:
    chunks = retrieve(state["question"])
    return {**state, "retrieved_chunks": chunks}


# ── Edge conditions ───────────────────────────────────────────────────────────

def _after_input_guard(state: AgentState) -> str:
    return "blocked" if state.get("blocked_by") else "retrieve"


def _after_scope_check(state: AgentState) -> str:
    return "rerank" if state.get("in_scope") else "out_of_scope"


def _after_output_guard(state: AgentState) -> str:
    return "end" if state.get("output_guard_ok") else "generate"


# ── Terminal nodes ────────────────────────────────────────────────────────────

def _blocked(state: AgentState) -> AgentState:
    return {**state, "answer": state.get("block_reason", "Pergunta não pôde ser processada.")}


def _out_of_scope(state: AgentState) -> AgentState:
    return {
        **state,
        "answer": (
            "Essa pergunta parece estar fora dos materiais do curso. "
            "Reformule ou verifique se o assunto está coberto."
        ),
    }


# ── Build graph ───────────────────────────────────────────────────────────────

def build_graph() -> Any:
    g = StateGraph(AgentState)

    g.add_node("input_guard", input_guard)
    g.add_node("retrieve", _retrieve)
    g.add_node("scope_check", scope_check)
    g.add_node("rerank", rerank)
    g.add_node("generate", generate)
    g.add_node("output_guard", output_guard)
    g.add_node("blocked", _blocked)
    g.add_node("out_of_scope", _out_of_scope)

    g.set_entry_point("input_guard")
    g.add_conditional_edges("input_guard", _after_input_guard, {"blocked": "blocked", "retrieve": "retrieve"})
    g.add_edge("retrieve", "scope_check")
    g.add_conditional_edges("scope_check", _after_scope_check, {"rerank": "rerank", "out_of_scope": "out_of_scope"})
    g.add_edge("rerank", "generate")
    g.add_edge("generate", "output_guard")
    g.add_conditional_edges("output_guard", _after_output_guard, {"end": END, "generate": "generate"})
    g.add_edge("blocked", END)
    g.add_edge("out_of_scope", END)

    return g.compile()


_graph = None


def ask(question: str) -> dict:
    """Public API: run the agent and return answer + sources."""
    global _graph
    if _graph is None:
        _graph = build_graph()

    state = _graph.invoke({"question": question, "generate_attempts": 0})
    sources = [
        {
            "file": c.file_name,
            "subject": c.subject,
            "page": c.page_number,
            "score": round(c.score, 4),
        }
        for c in state.get("reranked_chunks", [])
    ]
    return {
        "answer": state.get("answer", ""),
        "sources": sources,
        "blocked_by": state.get("blocked_by"),
        "in_scope": state.get("in_scope", True),
    }
