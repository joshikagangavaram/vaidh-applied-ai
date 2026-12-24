"""Conservative, local rules for entities with exact source spans."""
from __future__ import annotations

import re

from .models import ExtractedEntity

_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AMOUNT", re.compile(r"(?i)(?:\bINR\s*|\bRs\.?\s*|₹\s*)[0-9०-९][0-9०-९,]*(?:\.[0-9]{1,2})?|\b[0-9०-९][0-9०-९,]*(?:\.[0-9]{1,2})?\s*(?:रुपये|रुपया|रु\.?)")),
    ("DATE", re.compile(r"\b(?:\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+(?:जनवरी|फ़रवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|अक्टूबर|नवंबर|दिसंबर)\s+\d{4})\b", re.IGNORECASE)),
    ("LEGAL_REFERENCE", re.compile(r"\bSection\s+\d+[A-Za-z]?(?:\s*\(\d+\))*|\b[A-Z][A-Za-z&'.-]*(?:\s+[A-Z][A-Za-z&'.-]*){0,7}\s+Act(?:,\s*\d{4})?\b|\bधारा\s*[0-9०-९]+(?:\s*\([0-9०-९]+\))*|[\u0900-\u097f][\u0900-\u097f\s&।'-]{0,80}?\s+अधिनियम(?:,?\s*\d{4})?")),
    ("PERSON", re.compile(r"\b(?i:Mr\.?|Mrs\.?|Ms\.?|Dr\.?|Shri|Smt\.?|Adv\.?|Advocate)\s+([A-Z][\w'’-]*(?:\s+[A-Z][\w'’-]*){0,3})")),
    ("PERSON", re.compile(r"\b(?i:Petitioner|Respondent|Client|Witness)\s*:\s*([A-Z][\w'’-]*(?:\s+[A-Z][\w'’-]*){0,3})")),
    ("PERSON", re.compile(r"(?:श्री|श्रीमती|सुश्री)\s+([\u0900-\u097f]+(?:\s+[\u0900-\u097f]+){0,3})")),
    ("ORGANIZATION", re.compile(r"\b(?!(?:[A-Z]\d+)\.\s)[A-Z][\w&'’.()-]*(?:\s+[A-Z][\w&'’.()-]*){0,5}\s+(?:Ltd\.?|Limited|LLP|Inc\.?|Corporation|Company|Bank|University|Components|Trading)\b")),
    ("ORGANIZATION", re.compile(r"[\u0900-\u097f][\u0900-\u097f\s&।'-]{0,60}?\s+(?:लिमिटेड|निगम|कंपनी|बैंक)\b")),
)


def extract_entities(text: str, document_id: str, version_id: str, scope: str, page_number: int) -> tuple[ExtractedEntity, ...]:
    candidates: list[tuple[int, int, str]] = []
    for entity_type, pattern in _PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span(1) if match.lastindex else match.span()
            if start < end:
                candidates.append((start, end, entity_type))
    selected: list[tuple[int, int, str]] = []
    for start, end, entity_type in sorted(candidates, key=lambda item: (item[0], -(item[1] - item[0]), item[2])):
        if not any(start < other_end and other_start < end for other_start, other_end, _ in selected):
            selected.append((start, end, entity_type))
    return tuple(ExtractedEntity(document_id, version_id, scope, page_number, text[start:end], kind, start, end) for start, end, kind in sorted(selected))

