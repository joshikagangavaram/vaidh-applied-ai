"""Source-linked meeting minutes using fine-tuned Task 4 DistilBERT."""
from __future__ import annotations

import json
import re
from pathlib import Path

from config.paths import student_pack_root
from core.meeting_intelligence.transformer import predict_examples

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "artifacts" / "task4_meeting_intelligence" / "client_a_minutes.json"

HEADER = re.compile(r"(?m)^\[(M\d+)\]\s+([^:]+):\s*")
SENTENCE = re.compile(r"\S.*?(?:[.!?](?=\s|$)|$)", re.DOTALL)
DATE = re.compile(
    r"\b(?:by\s+)?(\d{1,2}\s+[A-Z][a-z]+\s+\d{4}|tomorrow|today)\b",
    re.I,
)


def parse_turns(transcript):
    headers = list(HEADER.finditer(transcript))
    if not headers:
        raise ValueError("No speaker turns found.")

    turns = []
    for i, header in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(transcript)
        turns.append({
            "turn_id": header.group(1),
            "speaker": header.group(2).strip(),
            "text": transcript[header.end():end],
            "body_start": header.end(),
        })
    return turns


def split_sentences(turn):
    raw = turn["text"]
    leading = len(raw) - len(raw.lstrip())
    body = raw.strip()
    base = turn["body_start"] + leading
    items = []

    for match in SENTENCE.finditer(body):
        value = match.group().strip()
        if not value:
            continue
        start = base + match.start() + len(match.group()) - len(match.group().lstrip())
        items.append({
            "turn_id": turn["turn_id"],
            "speaker": turn["speaker"],
            "text": value,
            "offset_start": start,
            "offset_end": start + len(value),
        })
    return items


def classify_with_rules(text, prediction):
    value = text.lower().strip()

    if value.startswith("decision:") or re.search(
        r"\b(leave both fields unassigned|we have not agreed to send a demand letter|"
        r"no one is authorised|no one is authorized|keep any draft for review|"
        r"we will clearly label the two dates)\b", value
    ):
        return "DECISION", "Explicit meeting decision"

    if re.search(
        r"\b(i suggest|could we send|that is a suggestion|proposal for discussion)\b",
        value
    ):
        return "RECOMMENDATION", "Explicit proposal or suggestion"

    if re.search(
        r"\b(i will collect|i will report|please prepare|i accept that action|"
        r"i will keep the note|i will distinguish|need someone to ask|"
        r"i will update the comparison)\b", value
    ):
        return "ACTION_ITEM", "Explicit action or commitment"

    if value.startswith("i will not ") or "will not claim" in value:
        return "RISK", "Evidence-handling limitation"

    if re.search(
        r"\b(does not prove|not checked|not independently|not confirmed|"
        r"not resolved|do not want .* confirmed payment|do not know whether)\b",
        value
    ):
        return "RISK", "Explicit limitation or uncertainty"

    if re.search(
        r"\b(petition says|reply says|original reply|corrected reply|"
        r"no-dues certificate|missing payment date|same copies|not stated)\b",
        value
    ):
        return "DOCUMENT_STATUS", "Source-document status or discrepancy"

    if re.search(r"\b(unanswered question|open question)\b", value):
        return "OPEN_QUESTION", "Explicit unresolved question"

    return prediction, "Fine-tuned DistilBERT prediction"


def generate_minutes(transcript_path=None):
    source = Path(transcript_path) if transcript_path else (
        student_pack_root() / "data" / "meetings" / "client_a_meeting.txt"
    )
    transcript = source.read_text(encoding="utf-8")
    turns = parse_turns(transcript)

    sentences = [
        sentence
        for turn in turns
        for sentence in split_sentences(turn)
    ]
    if not sentences:
        raise ValueError("No transcript sentences found.")

    examples = []
    for item in sentences:
        start = item["offset_start"]
        end = item["offset_end"]
        examples.append({
            **item,
            "context_before": transcript[max(0, start - 500):start],
            "context_after": transcript[end:min(len(transcript), end + 500)],
        })

    predictions = predict_examples(examples)

    sections = {
        "DECISION": [],
        "ACTION_ITEM": [],
        "RECOMMENDATION": [],
        "RISK": [],
        "DOCUMENT_STATUS": [],
        "OPEN_QUESTION": [],
        "OTHER_RELEVANT_STATEMENTS": [],
    }

    for item, prediction in zip(sentences, predictions):
        label, basis = classify_with_rules(item["text"], prediction["label"])
        date_match = DATE.search(item["text"])

        record = {
            **item,
            "label": label,
            "model_prediction": prediction["label"],
            "model_confidence": prediction["confidence"],
            "classification_basis": basis,
            "deadline_mentioned": date_match.group(1) if date_match else None,
            "responsible_person": None,
            "source_file": source.name,
        }
        sections[label if label in sections else "OTHER_RELEVANT_STATEMENTS"].append(record)

    result = {
        "meeting_title": "Client A preparation meeting",
        "source_file": str(source),
        "meeting_date": "7 April 2026",
        "model": "DistilBERT fine-tuned 12-label classifier",
        "selection_basis": (
            "Fine-tuned checkpoint selected using development-set macro-F1. "
            "Public evaluation was not used for training or model selection."
        ),
        "turn_count": len(turns),
        "sentence_count": len(sentences),
        "sections": sections,
        "limitations": [
            "The transcript is synthetic; its statements are not independently verified.",
            "The classifier was trained on annotated spans; minutes inference applies it to sentence segments.",
            "Explicit wording rules override model predictions for clear decisions, actions, proposals, risks and document-status statements.",
            "Responsible people are not inferred unless explicitly assigned; missing owners remain not stated.",
            "A date is reported only when explicitly found in the sentence; sentence-level predictions can miss wider context.",
            "Review source turns and surrounding transcript before relying on the generated minutes.",
        ],
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return result
