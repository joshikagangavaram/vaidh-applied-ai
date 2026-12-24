"""Prepare deterministic public legal passages without rewriting source records."""
from __future__ import annotations

import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import Settings
from config.paths import student_pack_root
from core.document_processing.corpus import prepare_corpus_passages


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    pack_root = student_pack_root()
    source = pack_root / "data" / "clean_corpus" / "documents.jsonl"
    output = Settings.from_env().data_dir / "legal_passages.jsonl"
    started = time.perf_counter()
    result = prepare_corpus_passages(source, output)
    print(f"records={result.record_count} words={result.source_words} passages={result.passage_count} elapsed_seconds={time.perf_counter()-started:.3f}")


if __name__ == "__main__":
    main()
