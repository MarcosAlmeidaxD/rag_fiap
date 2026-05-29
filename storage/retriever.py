"""Vector search against pgvector using cosine similarity."""
import logging
from dataclasses import dataclass

import psycopg2
from sentence_transformers import SentenceTransformer

from config.settings import settings

logger = logging.getLogger(__name__)

_embed_model: SentenceTransformer | None = None


def _get_embed_model() -> SentenceTransformer:
    global _embed_model
    if _embed_model is None:
        logger.info("Loading embed model %s...", settings.embed_model)
        _embed_model = SentenceTransformer(settings.embed_model, device=settings.embed_device)
    return _embed_model


@dataclass
class RetrievedChunk:
    chunk_id: int
    doc_id: int
    file_name: str
    subject: str
    page_number: int | None
    content: str
    score: float


def embed_query(query: str) -> list[float]:
    model = _get_embed_model()
    vec = model.encode(query, normalize_embeddings=True, device=settings.embed_device)
    return vec.tolist()


def retrieve(query: str, k: int | None = None) -> list[RetrievedChunk]:
    """Retrieve top-k chunks from pgvector using cosine similarity."""
    k = k or settings.retrieval_k
    vec = embed_query(query)

    conn = psycopg2.connect(settings.app_dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    c.id,
                    c.doc_id,
                    d.file_name,
                    d.subject,
                    c.page_number,
                    c.content,
                    1 - (c.embedding <=> %s::vector) AS score
                FROM chunks c
                JOIN documents d ON d.id = c.doc_id
                ORDER BY c.embedding <=> %s::vector
                LIMIT %s
                """,
                (vec, vec, k),
            )
            rows = cur.fetchall()
    finally:
        conn.close()

    return [
        RetrievedChunk(
            chunk_id=r[0],
            doc_id=r[1],
            file_name=r[2],
            subject=r[3],
            page_number=r[4],
            content=r[5],
            score=float(r[6]),
        )
        for r in rows
    ]
