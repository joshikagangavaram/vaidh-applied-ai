"""Small transparent entity check against a supplied checked text reference."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.document_processing.entities import extract_entities


def main() -> None:
    root = Path(__file__).resolve().parents[2] / "student_pack" / "Applied_AI_Student_Pack"
    reference_file = root / "data" / "references" / "ocr_ground_truth.jsonl"
    records = [json.loads(line) for line in reference_file.read_text(encoding="utf-8").splitlines() if line.strip()]
    # Manually checked exact amount spans from the two supplied reference texts.
    expected_by_document = {
        "controlled-ocr-en": {("AMOUNT", "INR 480,000"), ("AMOUNT", "INR 80,000")},
        "controlled-ocr-hi": {("AMOUNT", "4,80,000 \u0930\u0941\u092a\u092f\u0947"), ("AMOUNT", "80,000 \u0930\u0941\u092a\u092f\u0947")},
    }
    expected: set[tuple[str, str, str]] = set()
    predicted: set[tuple[str, str, str]] = set()
    for record in records:
        doc_id = record["document_id"]
        if doc_id not in expected_by_document:
            continue
        expected.update((doc_id, kind, text) for kind, text in expected_by_document[doc_id])
        entities = extract_entities(record["reference_text"], doc_id, "reference", "public", record["page"])
        predicted.update((doc_id, entity.entity_type, entity.text) for entity in entities)
    true_positive = len(expected & predicted)
    false_positive = len(predicted - expected)
    false_negative = len(expected - predicted)
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    print(f"checked_pages=2 checked_languages=en,hi expected_entities={len(expected)} predicted_entities={len(predicted)} TP={true_positive} FP={false_positive} FN={false_negative} precision={precision:.3f} recall={recall:.3f} f1={f1:.3f}")
    print("scope=manually checked AMOUNT spans only; exact document/type/text matching. Does not measure PERSON, ORGANIZATION, DATE or LEGAL_REFERENCE quality and is not OCR evaluation.")


if __name__ == "__main__":
    main()
