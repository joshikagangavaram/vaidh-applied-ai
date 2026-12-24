"""Deterministic source-linked passage segmentation."""
from __future__ import annotations

import hashlib
from collections.abc import Sequence

from .models import PageExtraction, PassageRecord


def _chunk_ends(text: str, max_chars: int, overlap: int) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start = 0
    while start < len(text):
        hard_end = min(len(text), start + max_chars)
        end = hard_end
        if hard_end < len(text):
            minimum = start + max_chars // 2
            candidates = (text.rfind("\n\n", minimum, hard_end), text.rfind("\n", minimum, hard_end), text.rfind(". ", minimum, hard_end))
            cut = max(candidates)
            if cut >= minimum:
                end = cut + (2 if text[cut:cut + 2] == ". " else 1)
        spans.append((start, end))
        if end >= len(text):
            break
        start = max(start + 1, end - overlap)
    return spans


def _passage_id(document_id: str, version_id: str, page_label: str, start: int, end: int, text: str) -> str:
    stable = f"{document_id}|{version_id}|{page_label}|{start}|{end}|{text}".encode("utf-8")
    return "passage-" + hashlib.sha256(stable).hexdigest()


def segment_pages(pages: Sequence[PageExtraction], max_chars: int = 1200, overlap: int = 120) -> tuple[PassageRecord, ...]:
    if max_chars < 100 or overlap < 0 or overlap >= max_chars:
        raise ValueError("max_chars must be >= 100 and overlap must be in [0, max_chars)")
    records: list[PassageRecord] = []
    for page in pages:
        for start, end in _chunk_ends(page.text, max_chars, overlap):
            source_text = page.text[start:end]
            label = str(page.page_number)
            records.append(PassageRecord(_passage_id(page.document_id, page.version_id, label, start, end, source_text), page.document_id, page.version_id, page.scope, page.page_number, (page.page_number, page.page_number), source_text, start, end))
    return tuple(records)


def segment_corpus_text(document_id: str, text: str, page_map: Sequence[dict] | None = None, version_id: str = "source", scope: str = "public", max_chars: int = 1200, overlap: int = 120) -> tuple[PassageRecord, ...]:
    """Chunk supplied legal text unchanged with document-global Unicode offsets."""
    if max_chars < 100 or overlap < 0 or overlap >= max_chars:
        raise ValueError("max_chars must be >= 100 and overlap must be in [0, max_chars)")
    records: list[PassageRecord] = []
    for start, end in _chunk_ends(text, max_chars, overlap):
        mapped = [entry["page"] for entry in (page_map or ()) if start < entry["offset_end"] and entry["offset_start"] < end]
        page_range = (min(mapped), max(mapped)) if mapped else None
        source_text = text[start:end]
        label = f"{page_range[0]}-{page_range[1]}" if page_range else "text"
        records.append(PassageRecord(_passage_id(document_id, version_id, label, start, end, source_text), document_id, version_id, scope, None, page_range, source_text, start, end))
    return tuple(records)

