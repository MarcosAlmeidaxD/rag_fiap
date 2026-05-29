from config.settings import settings


def scope_check(state: dict) -> dict:
    chunks = state.get("retrieved_chunks", [])
    if not chunks:
        return {**state, "in_scope": False}

    top_score = max(c.score for c in chunks)
    in_scope = top_score >= settings.scope_check_threshold
    return {**state, "in_scope": in_scope, "top_score": top_score}
