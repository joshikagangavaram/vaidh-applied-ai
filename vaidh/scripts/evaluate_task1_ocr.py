"""Run real local OCR and compare the two controlled pages with checked text."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.document_processing.catalog import SampleCatalog
from core.document_processing.ocr import TesseractOcr
from core.document_processing.processor import extract_pdf


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split())


def edit_distance(left: str, right: str) -> int:
    previous = list(range(len(right) + 1))
    for index, left_char in enumerate(left, start=1):
        current = [index]
        for other_index, right_char in enumerate(right, start=1):
            current.append(min(current[-1] + 1, previous[other_index] + 1, previous[other_index - 1] + (left_char != right_char)))
        previous = current
    return previous[-1]


def main() -> int:
    pack_root = Path(__file__).resolve().parents[2] / "student_pack" / "Applied_AI_Student_Pack"
    catalog = SampleCatalog(pack_root)
    references = {item["document_id"]: item for item in (json.loads(line) for line in (pack_root / "data/references/ocr_ground_truth.jsonl").read_text(encoding="utf-8").splitlines() if line.strip())}
    engine = TesseractOcr()
    completed = 0
    for sample in catalog.samples:
        if sample.document_id not in {"controlled-ocr-en", "controlled-ocr-hi"}:
            continue
        reference = references[sample.document_id]["reference_text"]
        result = extract_pdf(sample.path.read_bytes(), sample.name, sample.scope, sample.document_id, sample.version_id, sample.language, sample.pages, ocr_provider=engine)
        if not result.pages or result.pages[0].status != "ocr_extracted":
            status = result.pages[0].status if result.pages else result.status
            detail = result.pages[0].error if result.pages else result.error
            print(f"document={sample.document_id} status={status} detail={detail or ''}")
            continue
        actual, expected = normalized(result.pages[0].text), normalized(reference)
        cer = edit_distance(actual, expected) / max(1, len(expected))
        print(f"document={sample.document_id} status=ocr_extracted chars={len(expected)} CER={cer:.4f}")
        completed += 1
    print(f"pages_scored={completed} pages_requested=2 normalization=NFKC+whitespace-collapse")
    return 0 if completed == 2 else 2


if __name__ == "__main__":
    raise SystemExit(main())
