import re

CITATION_PATTERN = re.compile(r"\[(\d+)\]")
MAX_REGENERATIONS = 2


def output_guard(state: dict) -> dict:
    answer = state.get("answer", "")
    chunks = state.get("reranked_chunks", [])
    attempts = state.get("generate_attempts", 0)

    citations = CITATION_PATTERN.findall(answer)
    valid_indices = set(str(i) for i in range(1, len(chunks) + 1))

    has_valid_citation = any(c in valid_indices for c in citations)

    if not has_valid_citation and attempts < MAX_REGENERATIONS:
        return {**state, "output_guard_ok": False, "output_guard_reason": "missing_citation"}

    # check_grounded: verify answer is not hallucinating (simple heuristic)
    if chunks:
        context_words = set(" ".join(c.content for c in chunks).lower().split())
        answer_words = set(answer.lower().split())
        overlap = len(answer_words & context_words) / max(len(answer_words), 1)
        if overlap < 0.05 and attempts < MAX_REGENERATIONS:
            return {**state, "output_guard_ok": False, "output_guard_reason": "not_grounded"}

    return {**state, "output_guard_ok": True}
