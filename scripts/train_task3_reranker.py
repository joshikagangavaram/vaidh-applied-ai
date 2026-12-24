"""Train and compare Task 3 reranker configurations using held-out validation."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.reranking.features import FEATURE_NAMES, extract_features
from core.reranking.model import LogisticReranker

ANNOTATIONS = ROOT / "data" / "task3_annotation_candidates.json"
OUTPUT = ROOT / "artifacts" / "task3_model_selection.json"

CONFIGURATIONS = {
    "full_features": list(range(len(FEATURE_NAMES))),
    "without_bigram_overlap": [
        i for i, name in enumerate(FEATURE_NAMES)
        if name != "bigram_coverage"
    ],
}


def load_annotations():
    rows = json.loads(ANNOTATIONS.read_text(encoding="utf-8"))
    train, dev = [], []

    for question in rows:
        labelled = [
            candidate for candidate in question["candidates"]
            if candidate["label"] in (0, 1)
        ]

        for candidate in labelled:
            item = {
                "question_id": question["question_id"],
                "question": question["question"],
                "case_family_id": question["case_family_id"],
                "passage_id": candidate["passage_id"],
                "document_id": candidate["document_id"],
                "offset_start": candidate["offset_start"],
                "offset_end": candidate["offset_end"],
                "text": candidate["text"],
                "label": candidate["label"],
                "reason": candidate["reason"],
            }

            if question["split"] == "train":
                train.append(item)
            elif question["split"] == "dev":
                dev.append(item)
            else:
                raise ValueError(f"Unknown split: {question['split']}")

    return train, dev


def grouped_mrr(model, rows, feature_indices):
    grouped = {}

    for row in rows:
        features = extract_features(row["question"], row["text"])
        grouped.setdefault(row["question_id"], []).append(
            (row, [features[i] for i in feature_indices])
        )

    per_question = {}

    for question_id, candidates in grouped.items():
        matrix = np.asarray([features for _, features in candidates])
        scores = model.predict_proba(matrix)

        ranked = sorted(
            zip(candidates, scores),
            key=lambda item: (
                -float(item[1]),
                item[0][0]["passage_id"],
            ),
        )

        seen_documents = set()
        reciprocal_rank = 0.0
        top5 = []

        for (row, _), score in ranked:
            document_id = row["document_id"]

            if document_id in seen_documents:
                continue

            seen_documents.add(document_id)
            top5.append({
                "document_id": document_id,
                "passage_id": row["passage_id"],
                "score": float(score),
                "label": row["label"],
            })

            if len(top5) == 5:
                break

        for rank, item in enumerate(top5, 1):
            if item["label"] == 1:
                reciprocal_rank = 1.0 / rank
                break

        per_question[question_id] = {
            "mrr_at_5": reciprocal_rank,
            "top_5": top5,
        }

    mean_mrr = (
        sum(item["mrr_at_5"] for item in per_question.values())
        / max(1, len(per_question))
    )

    return mean_mrr, per_question


def main():
    if not ANNOTATIONS.exists():
        raise FileNotFoundError(ANNOTATIONS)

    train, dev = load_annotations()

    if len(train) < 60:
        raise ValueError(f"Expected at least 60 training pairs; found {len(train)}")

    if len({r["question_id"] for r in train}) < 10:
        raise ValueError("Training requires at least 10 distinct questions.")

    if len({r["case_family_id"] for r in train}) < 5:
        raise ValueError("Training requires at least 5 case families.")

    train_families = {r["case_family_id"] for r in train}
    dev_families = {r["case_family_id"] for r in dev}

    if train_families & dev_families:
        raise ValueError("Train/dev case-family leakage detected.")

    if len({r["question_id"] for r in dev}) < 3:
        raise ValueError("Validation requires at least 3 questions.")

    if len(dev_families) < 2:
        raise ValueError("Validation requires at least 2 held-out families.")

    results = {}

    for name, indices in CONFIGURATIONS.items():
        x_train = [
            [extract_features(r["question"], r["text"])[i] for i in indices]
            for r in train
        ]
        y_train = [r["label"] for r in train]

        model = LogisticReranker()
        model.fit(x_train, y_train)

        mrr, per_question = grouped_mrr(model, dev, indices)

        results[name] = {
            "feature_names": [FEATURE_NAMES[i] for i in indices],
            "training_pairs": len(train),
            "validation_pairs": len(dev),
            "validation_questions": len({r["question_id"] for r in dev}),
            "validation_families": sorted(dev_families),
            "validation_mrr_at_5": mrr,
            "per_question": per_question,
        }

        print(f"{name}: validation MRR@5 = {mrr:.4f}")

    selected = max(
        results,
        key=lambda name: (
            results[name]["validation_mrr_at_5"],
            name == "full_features",
        ),
    )

    output = {
        "experiment": "task3_reranker_model_selection",
        "metric": "mean per-question MRR@5",
        "training_pairs": len(train),
        "training_questions": len({r["question_id"] for r in train}),
        "training_families": sorted(train_families),
        "validation_pairs": len(dev),
        "validation_questions": len({r["question_id"] for r in dev}),
        "validation_families": sorted(dev_families),
        "selection_rule": "Highest validation MRR@5; full_features wins exact ties.",
        "selected_configuration": selected,
        "configurations": results,
        "final_training_completed": False,
        "public_evaluation_completed": False,
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"\nSelected configuration: {selected}")
    print(f"Saved: {OUTPUT}")
    print("Validation labels were not used to fit model weights.")


if __name__ == "__main__":
    main()
