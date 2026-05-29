"""Tests for ingestion validators."""
import hashlib
from pathlib import Path
import tempfile

from ingestion.validators import compute_checksum, validate_markdown


def test_checksum_deterministic(tmp_path):
    f = tmp_path / "test.txt"
    f.write_bytes(b"hello world")
    c1 = compute_checksum(f)
    c2 = compute_checksum(f)
    assert c1 == c2
    assert c1 == hashlib.md5(b"hello world").hexdigest()


def test_validate_markdown_ok(tmp_path):
    f = tmp_path / "note.md"
    f.write_text("# Hello\nContent here.", encoding="utf-8")
    ok, err = validate_markdown(f)
    assert ok is True
    assert err == ""


def test_validate_markdown_bad_encoding(tmp_path):
    f = tmp_path / "bad.md"
    f.write_bytes(b"\xff\xfe invalid")
    ok, err = validate_markdown(f)
    assert ok is False
