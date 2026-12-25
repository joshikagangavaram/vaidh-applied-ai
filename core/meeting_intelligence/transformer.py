"""Local CPU inference for the fine-tuned Task 4 DistilBERT model."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = (
    ROOT
    / "artifacts"
    / "task4_meeting_intelligence"
    / "transformer"
    / "vaidh_finetuned_model"
)

_model = None
_tokenizer = None


def load_model():
    """Load the saved fine-tuned model without downloading anything."""
    global _model, _tokenizer

    if _model is None or _tokenizer is None:
        if not MODEL_DIR.is_dir():
            raise FileNotFoundError(f"Fine-tuned model not found: {MODEL_DIR}")

        _tokenizer = AutoTokenizer.from_pretrained(
            str(MODEL_DIR), local_files_only=True
        )
        _model = AutoModelForSequenceClassification.from_pretrained(
            str(MODEL_DIR), local_files_only=True
        )
        _model.to(torch.device("cpu"))
        _model.eval()

    return _tokenizer, _model


def format_example(example: dict[str, Any]) -> str:
    """Format a span with speaker and surrounding transcript context."""
    before = str(example.get("context_before", ""))[-350:]
    after = str(example.get("context_after", ""))[:350]
    speaker = str(example.get("speaker", "Unknown"))
    target = str(example["text"])

    return (
        f"Speaker: {speaker}\n"
        f"Context before: {before}\n"
        f"[TARGET SPAN] {target} [/TARGET SPAN]\n"
        f"Context after: {after}"
    )


def predict_examples(
    examples: list[dict[str, Any]], batch_size: int = 8
) -> list[dict[str, Any]]:
    """Predict one of the 12 meeting roles for every supplied span."""
    if not examples:
        return []

    tokenizer, model = load_model()
    texts = [format_example(example) for example in examples]
    results = []

    with torch.inference_mode():
        for start in range(0, len(texts), batch_size):
            batch_texts = texts[start:start + batch_size]
            encoded = tokenizer(
                batch_texts,
                max_length=256,
                truncation=True,
                padding=True,
                return_tensors="pt",
            )
            logits = model(**encoded).logits
            probabilities = torch.softmax(logits, dim=-1)

            scores, indices = probabilities.max(dim=-1)

            for score, index in zip(scores.tolist(), indices.tolist()):
                label = model.config.id2label[int(index)]
                results.append({
                    "label": label,
                    "confidence": float(score),
                })

    return results
