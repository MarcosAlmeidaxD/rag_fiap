import logging

from FlagEmbedding import FlagReranker

from config.settings import settings

logger = logging.getLogger(__name__)

_reranker: FlagReranker | None = None


def _get_reranker() -> FlagReranker:
    global _reranker
    if _reranker is None:
        logger.info("Loading reranker %s...", settings.rerank_model)
        _reranker = FlagReranker(settings.rerank_model, use_fp16=True, device=settings.embed_device)
    return _reranker


def rerank(state: dict) -> dict:
    question = state["question"]
    chunks = state.get("retrieved_chunks", [])
    top_n = settings.rerank_top_n

    if not chunks:
        return {**state, "reranked_chunks": []}

    reranker = _get_reranker()
    pairs = [[question, c.content] for c in chunks]
    scores = reranker.compute_score(pairs, normalize=True)

    scored = sorted(zip(scores, chunks), key=lambda x: x[0], reverse=True)
    top = [chunk for _, chunk in scored[:top_n]]

    return {**state, "reranked_chunks": top}
