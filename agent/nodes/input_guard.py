import re
import time
from collections import deque

# Rate limit: 20 requests per 60 seconds (in-memory, single user)
_request_times: deque = deque()
RATE_LIMIT = 20
RATE_WINDOW = 60

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+|the\s+)?(previous|above|prior)\s+(instructions|prompts)", re.I),
    re.compile(r"you\s+are\s+now\b", re.I),
    re.compile(r"system\s*:", re.I),
    re.compile(r"</?\s*system\s*>", re.I),
    re.compile(r"<\|im_start\|>", re.I),
    re.compile(r"forget\s+everything", re.I),
    re.compile(r"\bact\s+as\b", re.I),
    re.compile(r"\bpretend\s+to\s+be\b", re.I),
    re.compile(r"\bjailbreak\b", re.I),
    re.compile(r"\bdan\b.*mode", re.I),
]


def input_guard(state: dict) -> dict:
    question = state.get("question", "")

    if len(question) > 500:
        return {**state, "blocked_by": "input_guard", "block_reason": "Pergunta muito longa (máx 500 chars)."}

    now = time.time()
    while _request_times and now - _request_times[0] > RATE_WINDOW:
        _request_times.popleft()
    if len(_request_times) >= RATE_LIMIT:
        return {**state, "blocked_by": "input_guard", "block_reason": "Limite de requisições atingido. Aguarde um momento."}
    _request_times.append(now)

    for pattern in INJECTION_PATTERNS:
        if pattern.search(question):
            return {**state, "blocked_by": "input_guard", "block_reason": "Pergunta não pôde ser processada."}

    return {**state, "blocked_by": None}
