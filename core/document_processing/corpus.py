"""Read-only preparation of source-addressable passages from supplied corpus JSONL."""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .passages import segment_corpus_text


@dataclass(frozen=True, slots=True)
class CorpusPreparation:
    record_count: int
    source_words: int
    passage_count: int
    output_path: Path


def prepare_corpus_passages(source_path: Path, output_path: Path, max_chars: int = 1200, overlap: int = 120) -> CorpusPreparation:
    """Write a derived JSONL file atomically; never alter the supplied source."""
    source_path, output_path = Path(source_path).resolve(), Path(output_path).resolve()
    if source_path == output_path:
        raise ValueError("Derived output must not overwrite the source corpus.")
    if not source_path.is_file():
        raise FileNotFoundError("Source corpus file is unavailable.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    record_count = word_count = passage_count = 0
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="\n", dir=output_path.parent, delete=False, suffix=".tmp") as output:
            temporary = Path(output.name)
            with source_path.open("r", encoding="utf-8") as source:
                for line_number, line in enumerate(source, start=1):
                    if not line.strip():
                        continue
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise ValueError(f"Invalid JSONL at source line {line_number}.") from exc
                    required = {"document_id", "text"}
                    if not required.issubset(record) or not isinstance(record["text"], str):
                        raise ValueError(f"Missing document_id or text at source line {line_number}.")
                    passages = segment_corpus_text(record["document_id"], record["text"], record.get("page_map"), "source", "public", max_chars, overlap)
                    for passage in passages:
                        output.write(json.dumps({
                            "passage_id": passage.passage_id,
                            "document_id": passage.document_id,
                            "version_id": passage.version_id,
                            "scope": passage.scope,
                            "page_range": passage.page_range,
                            "text": passage.text,
                            "offset_start": passage.start,
                            "offset_end": passage.end,
                            "offset_unit": "Unicode code points, zero-based, end-exclusive; document-global",
                        }, ensure_ascii=False) + "\n")
                    record_count += 1
                    word_count += len(record["text"].split())
                    passage_count += len(passages)
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(output_path)
    except Exception:
        if temporary:
            temporary.unlink(missing_ok=True)
        raise
    return CorpusPreparation(record_count, word_count, passage_count, output_path)

