"""Train and freeze both final Task 3 reranker configurations."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.reranking.features import FEATURE_NAMES, extract_features
from core.reranking.model import LogisticReranker

ANNOTATIONS = ROOT / "data" / "task3_annotation_candidates.json"
SELECTION = ROOT / "artifacts" / "task3_model_selection.json"
OUTPUT_DIR = ROOT / "artifacts" / "task3_models"

CONFIGURATIONS = {
    "full_features": list(range(len(FEATURE_NAMES))),
    "without_bigram_overlap": [
        i for i, name in enumerate(FEATURE_NAMES)
        if name != "bigram_coverage"
    ],
}


def load_training_pairs():
    questions = json.loads(ANNOTATIONS.read_text(encoding="utf-8"))
    rows = []

    for question in questions:
        if question["split"] != "train":
            continue

        for candidate in question["candidates"]:
            if candidate["label"] not in (0, 1):
                continue

            rows.append({
                "question_id": question["question_id"],
                "question": question["question"],
                "case_family_id": question["case_family_id"],
                "passage_id": candidate["passage_id"],
                "document_id": candidate["document_id"],
                "text": candidate["text"],
                "label": candidate["label"],
                "reason": candidate["reason"],
            })

    return rows


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    if not ANNOTATIONS.exists() or not SELECTION.exists():
        raise FileNotFoundError("Run the annotation and model-selection steps first.")

    selection = json.loads(SELECTION.read_text(encoding="utf-8"))
    selected = selection["selected_configuration"]

    if selected not in CONFIGURATIONS:
        raise ValueError(f"Unknown selected configuration: {selected}")

    rows = load_training_pairs()
    question_ids = {r["question_id"] for r in rows}
    family_ids = {r["case_family_id"] for r in rows}

    if len(rows) < 60 or len(question_ids) < 10 or len(family_ids) < 5:
        raise ValueError("Training annotation requirements are not satisfied.")

    for question_id in question_ids:
        labels = {
            r["label"] for r in rows
            if r["question_id"] == question_id
        }
        if labels != {0, 1}:
            raise ValueError(f"Question {question_id} lacks both labels.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    artifacts = {}

    for name, indices in CONFIGURATIONS.items():
        features = [
            [
                extract_features(row["question"], row["text"])[i]
                for i in indices
            ]
            for row in rows
        ]
        labels = [row["label"] for row in rows]

        model = LogisticReranker()
        model.fit(np.asarray(features), np.asarray(labels))

        checkpoint = OUTPUT_DIR / f"task3_reranker_{name}.npz"
        model.save(checkpoint)

        artifacts[name] = {
            "checkpoint": str(checkpoint.relative_to(ROOT)),
            "sha256": sha256(checkpoint),
            "feature_names": [FEATURE_NAMES[i] for i in indices],
            "training_pairs": len(rows),
        }

        print(f"Saved {name}: {checkpoint}")
        print(f"SHA-256: {artifacts[name]['sha256']}")

    manifest = {
        "experiment": "task3_final_reranker_training",
        "selected_configuration": selected,
        "selection_metric": "validation MRR@5",
        "selection_result": selection["configurations"][selected][
            "validation_mrr_at_5"
        ],
        "training_pairs": len(rows),
        "training_questions": len(question_ids),
        "training_families": sorted(family_ids),
        "validation_used_for_weight_fitting": False,
        "public_evaluation_used_for_weight_fitting": False,
        "model_parameters": {
            "algorithm": "NumPy logistic regression",
            "learning_rate": 0.05,
            "epochs": 1200,
            "l2": 0.01,
        },
        "artifacts": artifacts,
        "public_evaluation_completed": False,
    }

    manifest_path = OUTPUT_DIR / "training_manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\nFINAL TRAINING COMPLETE")
    print(f"Training pairs: {len(rows)}")
    print(f"Selected configuration: {selected}")
    print(f"Manifest: {manifest_path}")


if __name__ == "__main__":
    main()
