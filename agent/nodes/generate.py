import logging

from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, SystemMessage

from agent.prompts import SYSTEM_PROMPT, build_rag_prompt
from config.settings import settings

logger = logging.getLogger(__name__)

_llm: ChatOllama | None = None


def _get_llm() -> ChatOllama:
    global _llm
    if _llm is None:
        _llm = ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=0.1,
        )
    return _llm


def generate(state: dict) -> dict:
    question = state["question"]
    chunks = state.get("reranked_chunks", [])
    attempts = state.get("generate_attempts", 0)

    llm = _get_llm()
    user_prompt = build_rag_prompt(question, chunks)

    messages = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_prompt),
    ]

    response = llm.invoke(messages)
    answer = response.content

    return {**state, "answer": answer, "generate_attempts": attempts + 1}
