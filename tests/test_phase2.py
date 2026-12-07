"""Phase 2 chunking verification tests."""

import json
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
CHUNKS_PATH = ROOT_DIR / "Data" / "processed" / "chunks.json"


def test_chunks_file_exists_and_count():
    assert CHUNKS_PATH.is_file(), "Data/processed/chunks.json must exist"
    with CHUNKS_PATH.open("r", encoding="utf-8") as f:
        chunks = json.load(f)
    assert len(chunks) == 3000
    ids = {c["id"] for c in chunks}
    assert len(ids) == 3000


def test_chunks_documents_non_empty_and_within_limit():
    with CHUNKS_PATH.open("r", encoding="utf-8") as f:
        chunks = json.load(f)
    for c in chunks:
        doc = c["document"]
        assert isinstance(doc, str) and len(doc) > 0
        assert len(doc.split()) <= 250


def test_chunks_metadata_chromadb_scalar_types():
    with CHUNKS_PATH.open("r", encoding="utf-8") as f:
        chunks = json.load(f)
    allowed_types = (str, int, float, bool)
    for c in chunks:
        meta = c["metadata"]
        assert meta["title_id"] == c["id"]
        for k, v in meta.items():
            assert isinstance(v, allowed_types), f"Invalid metadata type for {k}: {type(v)}"

