"""Training and evaluation utilities for meeting semantic-role classification."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.pipeline import FeatureUnion, Pipeline

from core.meeting_intelligence.data import LABEL_NAMES, load_dataset


def _baseline_text(example: dict[str, Any]) -> str:
    return example["text"]


def _contextual_text(example: dict[str, Any]) -> str:
    current = example["text"]
    before = example["context_before"][-180:]
    after = example["context_after"][:180]

    return "\n".join([
        f"CURRENT SPAN: {current}",
        f"CURRENT SPAN: {current}",
        f"CURRENT SPAN: {current}",
        f"SPEAKER: {example['speaker']}",
        f"PREVIOUS SPAN: {example['previous_span']}",
        f"NEXT SPAN: {example['next_span']}",
        f"IMMEDIATE CONTEXT BEFORE: {before}",
        f"IMMEDIATE CONTEXT AFTER: {after}",
    ])


def _make_model() -> Pipeline:
    """Create a consistent CPU-friendly text classifier."""
    features = FeatureUnion([
        (
            "word",
            TfidfVectorizer(
                ngram_range=(1, 2),
                min_df=2,
                max_features=50000,
                sublinear_tf=True,
                strip_accents="unicode",
            ),
        ),
        (
            "character",
            TfidfVectorizer(
                analyzer="char_wb",
                ngram_range=(3, 5),
                min_df=2,
                max_features=30000,
                sublinear_tf=True,
            ),
        ),
    ])

    return Pipeline([
        ("features", features),
        (
            "classifier",
            LogisticRegression(
                C=2.0,
                max_iter=1000,
                class_weight="balanced",
                solver="lbfgs",
                random_state=42,
            ),
        ),
    ])


def _prepare(examples: list[dict[str, Any]], contextual: bool):
    text_builder = _contextual_text if contextual else _baseline_text
    texts = [text_builder(item) for item in examples]
    labels = [item["label"] for item in examples]
    return texts, labels


def _metrics(
    model: Pipeline,
    examples: list[dict[str, Any]],
    contextual: bool,
) -> dict[str, Any]:
    texts, labels = _prepare(examples, contextual)
    predictions = model.predict(texts)

    return {
        "accuracy": float(accuracy_score(labels, predictions)),
        "macro_f1": float(f1_score(
            labels,
            predictions,
            labels=list(LABEL_NAMES),
            average="macro",
            zero_division=0,
        )),
        "weighted_f1": float(f1_score(
            labels, predictions, average="weighted", zero_division=0
        )),
        "report": classification_report(
            labels,
            predictions,
            labels=list(LABEL_NAMES),
            output_dict=True,
            zero_division=0,
        ),
        "confusion_matrix": confusion_matrix(
            labels, predictions, labels=list(LABEL_NAMES)
        ).tolist(),
        "predictions": predictions.tolist(),
    }


def _split_summary(examples: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "examples": len(examples),
        "meetings": len({item["meeting_id"] for item in examples}),
    }


def train_and_evaluate() -> dict[str, Any]:
    """Train both models, select on dev, and evaluate once on public_eval."""
    dataset = load_dataset()

    train_examples = dataset["train"]
    dev_examples = dataset["dev"]
    public_examples = dataset["public_eval"]

    results = {}

    for name, contextual in (
        ("baseline", False),
        ("contextual", True),
    ):
        model = _make_model()
        train_texts, train_labels = _prepare(train_examples, contextual)

        model.fit(train_texts, train_labels)

        results[name] = {
            "model": model,
            "train": _split_summary(train_examples),
            "development": _metrics(model, dev_examples, contextual),
        }

        print(
            f"{name.upper()} | "
            f"Dev macro-F1: "
            f"{results[name]['development']['macro_f1']:.4f} | "
            f"Dev accuracy: "
            f"{results[name]['development']['accuracy']:.4f}"
        )

    selected_name = max(
        results,
        key=lambda name: results[name]["development"]["macro_f1"],
    )

    print("\nSELECTED MODEL:", selected_name)
    print("Selection criterion: development macro-F1")
    print("\nPUBLIC EVALUATION (held-out; not used for training or selection):")

    for name, contextual in (
        ("baseline", False),
        ("contextual", True),
    ):
        results[name]["public_evaluation"] = _metrics(
            results[name]["model"],
            public_examples,
            contextual,
        )

        evaluation = results[name]["public_evaluation"]
        print(
            f"{name.upper()} | "
            f"Public macro-F1: {evaluation['macro_f1']:.4f} | "
            f"Public accuracy: {evaluation['accuracy']:.4f}"
        )

    artifact_dir = Path("artifacts/task4_meeting_intelligence")
    artifact_dir.mkdir(parents=True, exist_ok=True)

    for name in ("baseline", "contextual"):
        joblib.dump(
            results[name]["model"],
            artifact_dir / f"{name}_model.joblib",
        )

    report = {
        "task": "Task 4 - Meeting Intelligence",
        "labels": list(LABEL_NAMES),
        "models": {
            name: {
                "train": results[name]["train"],
                "development": results[name]["development"],
                "public_evaluation": results[name]["public_evaluation"],
            }
            for name in results
        },
        "selected_model": selected_name,
        "selection_split": "dev",
        "selection_metric": "macro_f1",
        "public_evaluation_used_for_training": False,
        "public_evaluation_used_for_selection": False,
        "public_evaluation_split": _split_summary(public_examples),
    }

    report_path = artifact_dir / "evaluation_report.json"
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nARTIFACTS SAVED:", artifact_dir)
    print("Evaluation report:", report_path)

    return {
        "models": results,
        "selected_model": selected_name,
        "selection_split": "dev",
        "public_evaluation_used": False,
        "artifact_dir": str(artifact_dir),
    }


if __name__ == "__main__":
    train_and_evaluate()
