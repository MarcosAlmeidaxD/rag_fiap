"""Extraction, chunking, embedding and persistence pipeline."""
import logging
import time
from pathlib import Path

import pdfplumber
import psycopg2
from langchain.text_splitter import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

from config.settings import settings
from ingestion.validators import compute_checksum, validate_markdown, validate_pdf

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".pdf", ".md"}


def _get_connection(dsn: str):
    return psycopg2.connect(dsn)


def _already_indexed(conn, checksum: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM documents WHERE checksum = %s", (checksum,))
        return cur.fetchone() is not None


def _extract_text_pdf(path: Path) -> list[tuple[str, int]]:
    """Returns list of (text, page_number) for non-empty pages."""
    pages = []
    with pdfplumber.open(path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            text = text.strip()
            if text:
                pages.append((text, i))
    return pages


def _extract_text_md(path: Path) -> list[tuple[str, int]]:
    text = path.read_text(encoding="utf-8").strip()
    return [(text, 1)] if text else []


def _infer_subject(path: Path) -> str:
    """Use folder name as subject (e.g. 'Fase 1', 'Fase 2')."""
    return path.parent.name


def process_file(
    path: Path,
    course: str,
    embed_model: SentenceTransformer,
    splitter: RecursiveCharacterTextSplitter,
    conn,
) -> dict:
    """Ingest a single file. Returns a stats dict."""
    stats = {"file": path.name, "status": "skipped", "chunks": 0, "pages": 0, "error": ""}

    checksum = compute_checksum(path)
    if _already_indexed(conn, checksum):
        stats["status"] = "already_indexed"
        return stats

    ext = path.suffix.lower()
    if ext == ".pdf":
        ok, err = validate_pdf(path)
    elif ext == ".md":
        ok, err = validate_markdown(path)
    else:
        stats["status"] = "unsupported"
        return stats

    if not ok:
        stats["status"] = "validation_failed"
        stats["error"] = err
        return stats

    try:
        if ext == ".pdf":
            pages_text = _extract_text_pdf(path)
        else:
            pages_text = _extract_text_md(path)

        if not pages_text:
            stats["status"] = "no_text"
            return stats

        stats["pages"] = len(pages_text)
        subject = _infer_subject(path)

        with pdfplumber.open(path) if ext == ".pdf" else open(path) as f:
            total_pages = len(f.pages) if ext == ".pdf" else 1

        # Insert document record
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO documents (file_name, file_path, course, subject, doc_type, total_pages, checksum)
                VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id
                """,
                (path.name, str(path), course, subject, ext.lstrip("."), total_pages, checksum),
            )
            doc_id = cur.fetchone()[0]

        # Chunk and embed
        chunk_rows = []
        chunk_index = 0
        for text, page_num in pages_text:
            chunks = splitter.split_text(text)
            for chunk_text in chunks:
                chunk_rows.append((doc_id, chunk_index, page_num, chunk_text))
                chunk_index += 1

        # Embed in batch
        texts = [r[3] for r in chunk_rows]
        embeddings = embed_model.encode(
            texts,
            batch_size=32,
            show_progress_bar=False,
            normalize_embeddings=True,
            device=settings.embed_device,
        )

        # Persist chunks in batches of 50
        batch_size = 50
        for i in range(0, len(chunk_rows), batch_size):
            batch = chunk_rows[i : i + batch_size]
            batch_emb = embeddings[i : i + batch_size]
            with conn.cursor() as cur:
                for (d_id, c_idx, p_num, content), emb in zip(batch, batch_emb):
                    cur.execute(
                        """
                        INSERT INTO chunks (doc_id, chunk_index, page_number, content, embedding, token_count)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (d_id, c_idx, p_num, content, emb.tolist(), len(content.split())),
                    )
            conn.commit()

        stats["status"] = "indexed"
        stats["chunks"] = len(chunk_rows)

    except Exception as e:
        conn.rollback()
        stats["status"] = "error"
        stats["error"] = str(e)
        logger.error("Error processing %s: %s", path.name, e)

    return stats


def run_pipeline(folder: Path, course: str) -> list[dict]:
    """Run the full ingestion pipeline on a folder. Returns list of per-file stats."""
    logger.info("Loading embedding model %s on %s...", settings.embed_model, settings.embed_device)
    t0 = time.time()
    embed_model = SentenceTransformer(settings.embed_model, device=settings.embed_device)
    logger.info("Model loaded in %.1fs", time.time() - t0)

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    files = [
        p
        for p in sorted(folder.rglob("*"))
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    logger.info("Found %d files to process", len(files))

    conn = _get_connection(settings.ingest_dsn)
    all_stats = []

    for path in tqdm(files, desc="Ingesting"):
        stats = process_file(path, course, embed_model, splitter, conn)
        all_stats.append(stats)

    conn.close()
    return all_stats
