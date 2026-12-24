"""Dataset loading and contextual feature preparation for meeting intelligence."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config.paths import student_pack_root

LABEL_NAMES = (
    "OTHER",
    "FACT",
    "LEGAL_REFERENCE",
    "LEGAL_INTERPRETATION",
    "DOCUMENT_STATUS",
    "ACTION_ITEM",
    "DECISION",
    "RECOMMENDATION",
    "OPEN_QUESTION",
    "RISK",
    "SCHEDULED_EVENT",
    "DEADLINE",
)

SPLITS = ("train", "dev", "public_eval")


def _meeting_root() -> Path:
    return student_pack_root() / "data" / "meetings"


def load_split(split: str) -> list[dict[str, Any]]:
    """Load and validate one annotated meeting split."""
    if split not in SPLITS:
        raise ValueError(f"Unknown split: {split}")

    root = _meeting_root()
    annotation_path = root / f"{split}.jsonl"
    if not annotation_path.is_file():
        raise FileNotFoundError(annotation_path)

    records = []
    for line_number, line in enumerate(
        annotation_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not line.strip():
            continue

        meeting = json.loads(line)
        source_path = student_pack_root() / meeting["source_file"]
        transcript = source_path.read_text(encoding="utf-8")

        spans = meeting.get("spans", [])
        previous_end = -1

        for span in spans:
            start = span["offset_start"]
            end = span["offset_end"]
            label = span["label"]

            if label not in LABEL_NAMES:
                raise ValueError(
                    f"Unknown label {label!r} in {meeting['meeting_id']}"
                )
            if not (0 <= start < end <= len(transcript)):
                raise ValueError(
                    f"Invalid offsets in {meeting['meeting_id']}: {start}:{end}"
                )
            if transcript[start:end] != span["text"]:
                raise ValueError(
                    f"Source mismatch in {meeting['meeting_id']} "
                    f"at offsets {start}:{end}"
                )
            if start < previous_end:
                raise ValueError(
                    f"Overlapping or unordered spans in {meeting['meeting_id']}"
                )

            previous_end = end

        records.append({
            **meeting,
            "transcript": transcript,
            "split": split,
            "source_path": str(source_path),
        })

    return records


def build_examples(meetings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Build one contextual classification example per annotated span."""
    examples = []

    for meeting in meetings:
        transcript = meeting["transcript"]
        spans = meeting["spans"]

        for index, span in enumerate(spans):
            start = span["offset_start"]
            end = span["offset_end"]

            previous_span = spans[index - 1] if index > 0 else None
            next_span = spans[index + 1] if index + 1 < len(spans) else None

            context_start = max(0, start - 500)
            context_end = min(len(transcript), end + 500)

            examples.append({
                "meeting_id": meeting["meeting_id"],
                "source_file": meeting["source_file"],
                "turn_id": span["turn_id"],
                "span_id": span["span_id"],
                "speaker": span["speaker"],
                "text": span["text"],
                "previous_span": previous_span["text"] if previous_span else "",
                "next_span": next_span["text"] if next_span else "",
                "context_before": transcript[context_start:start],
                "context_after": transcript[end:context_end],
                "context_window": transcript[context_start:context_end],
                "label": span["label"],
                "offset_start": start,
                "offset_end": end,
                "transcript": transcript,
            })

    return examples


def load_dataset() -> dict[str, list[dict[str, Any]]]:
    """Load all splits without combining or leaking their records."""
    return {
        split: build_examples(load_split(split))
        for split in SPLITS
    }
