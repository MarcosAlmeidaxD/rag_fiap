import hashlib
import logging
from pathlib import Path

import pdfplumber

logger = logging.getLogger(__name__)

MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB


def compute_checksum(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_pdf(path: Path) -> tuple[bool, str]:
    """Returns (ok, reason). Logs a warning if PDF has no extractable text."""
    if path.stat().st_size > MAX_FILE_SIZE_BYTES:
        return False, f"File too large: {path.stat().st_size / 1e6:.1f} MB (max 50 MB)"

    try:
        with pdfplumber.open(path) as pdf:
            total_pages = len(pdf.pages)
            has_text = any(
                bool(page.extract_text())
                for page in pdf.pages[:5]  # sample first 5 pages
            )
        if not has_text:
            logger.warning("PDF may be image-only (no extractable text): %s", path.name)
        return True, ""
    except Exception as e:
        return False, str(e)


def validate_markdown(path: Path) -> tuple[bool, str]:
    if path.stat().st_size > MAX_FILE_SIZE_BYTES:
        return False, f"File too large"
    try:
        path.read_text(encoding="utf-8")
        return True, ""
    except UnicodeDecodeError as e:
        return False, f"UTF-8 decode error: {e}"
