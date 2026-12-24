"""Isolated Task 3 experiment using reconstructed annotations."""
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

ANNOTATIONS = ROOT / "data/task3_annotation_candidates_reannotated_draft.json"
ANNOTATION_MANIFEST = ROOT / "data/task3_reannotation_manifest.json"
SOURCE = ROOT / "data/task3_annotation_candidates.json"
BACKUP = ROOT / "data/task3_annotation_candidates_pre_reannotation_backup.json"

OUTPUT_DIR = ROOT / "artifacts/task3_reconstructed_experiment"

EXPECTED_SOURCE_HASH = (
    "55b206b27c5b4ef3307e7f5eb3fde30e2c4519b1da202f58dcf4e89e4b304595"
)
EXPECTED_DRAFT_HASH = (
    "8d9745db8880f8481d2d92aaabdb988acbf814c46ccf0643d71c7c425c102707"
)

CONFIGURATIONS = {
    "full_features": list(range(len(FEATURE_NAMES))),
    "without_bigram_overlap": [
        i for i, name in enumerate(FEATURE_NAMES)
        if name != "bigram_coverage"
    ],
}


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_inputs():
    for path in (ANNOTATIONS, ANNOTATION_MANIFEST, SOURCE, BACKUP):
        if not path.is_file():
            raise FileNotFoundError(path)

    manifest = json.loads(ANNOTATION_MANIFEST.read_text(encoding="utf-8"))

    if sha256(SOURCE) != EXPECTED_SOURCE_HASH:
        raise ValueError("Original annotation source hash changed.")

    if sha256(BACKUP) != EXPECTED_SOURCE_HASH:
        raise ValueError("Annotation backup hash changed.")

    if manifest["source_sha256"] != EXPECTED_SOURCE_HASH:
        raise ValueError("Source hash does not match reannotation manifest.")

    draft_hash = sha256(ANNOTATIONS)
    if draft_hash != EXPECTED_DRAFT_HASH:
        raise ValueError("Reconstructed draft hash changed.")

    if manifest["output_file"].replace("\\", "/") != (
        "data/task3_annotation_candidates_reannotated_draft.json"
    ):
        raise ValueError("Unexpected draft path in provenance manifest.")

    return manifest, draft_hash


def load_data():
    questions = json.loads(ANNOTATIONS.read_text(encoding="utf-8"))
    train, dev = [], []

    for question in questions:
        split = question["split"]

        if split not in {"train", "dev"}:
            raise ValueError(f"Unexpected split: {split}")

        for candidate in question["candidates"]:
            item = {
                "question_id": question["question_id"],
                "question": question["question"],
                "case_family_id": question["case_family_id"],
                "passage_id": candidate["passage_id"],
                "document_id": candidate["document_id"],
                "text": candidate["text"],
                "label": candidate["label"],
                "reason": candidate.get("reason", ""),
            }

            if split == "train":
                if item["label"] in (0, 1):
                    train.append(item)
            else:
                # Keep unlabelled candidates in the validation ranking pool.
                dev.append(item)

    return questions, train, dev


def validate_data(questions, train, dev):
    if len(train) != 324:
        raise ValueError(f"Expected 324 training labels; found {len(train)}")

    if sum(r["label"] == 1 for r in train) != 137:
        raise ValueError("Unexpected training positive count.")

    if sum(r["label"] == 0 for r in train) != 187:
        raise ValueError("Unexpected training negative count.")

    if sum(r["label"] in (0, 1) for r in dev) != 15:
        raise ValueError("Expected 15 labelled validation candidates.")

    if sum(r["label"] is None for r in dev) != 10:
        raise ValueError("Expected 10 unlabelled validation candidates.")

    if len({r["question_id"] for r in train}) != 10:
        raise ValueError("Expected 10 training questions.")

    if len({r["question_id"] for r in dev}) != 3:
        raise ValueError("Expected 3 validation questions.")

    train_families = {r["case_family_id"] for r in train}
    dev_families = {r["case_family_id"] for r in dev}

    if train_families & dev_families:
        raise ValueError("Train/dev case-family leakage detected.")

    for question_id in {r["question_id"] for r in train}:
        labels = {r["label"] for r in train if r["question_id"] == question_id}
        if labels != {0, 1}:
            raise ValueError(f"{question_id} does not contain both labels.")

    if OUTPUT_DIR.exists():
        raise FileExistsError(
            f"{OUTPUT_DIR} already exists. Refusing to overwrite it."
        )

    return train_families, dev_families


def grouped_mrr(model, rows, indices):
    # Evaluate only candidates with known labels.
    # Unlabelled candidates must not affect validation MRR.
    labelled_rows = [row for row in rows if row["label"] in (0, 1)]

    grouped = {}

    for row in labelled_rows:
        features = extract_features(row["question"], row["text"])
        grouped.setdefault(row["question_id"], []).append(
            (row, [features[i] for i in indices])
        )

    per_question = {}

    for question_id, candidates in grouped.items():
        matrix = np.asarray([features for _, features in candidates])
        scores = model.predict_proba(matrix)

        ranked = sorted(
            zip(candidates, scores),
            key=lambda pair: (
                -float(pair[1]),
                pair[0][0]["passage_id"],
            ),
        )

        seen_documents = set()
        top5 = []

        for (row, _), score in ranked:
            if row["document_id"] in seen_documents:
                continue

            seen_documents.add(row["document_id"])
            top5.append({
                "document_id": row["document_id"],
                "passage_id": row["passage_id"],
                "score": float(score),
                "label": row["label"],
            })

            if len(top5) == 5:
                break

        reciprocal_rank = 0.0
        for rank, item in enumerate(top5, 1):
            if item["label"] == 1:
                reciprocal_rank = 1.0 / rank
                break

        per_question[question_id] = {
            "mrr_at_5": reciprocal_rank,
            "top_5": top5,
        }

    mean_mrr = sum(
        item["mrr_at_5"] for item in per_question.values()
    ) / max(1, len(per_question))

    return mean_mrr, per_question
def main():
    annotation_manifest, draft_hash = validate_inputs()
    questions, train, dev = load_data()
    train_families, dev_families = validate_data(questions, train, dev)

    print("INPUT VALIDATION PASSED")
    print(f"Training pairs: {len(train)}")
    print(f"Validation candidates: {len(dev)}")
    print("Validation candidates include all 10 unlabelled passages.")

    results = {}

    if OUTPUT_DIR.exists():
       raise FileExistsError(
          f"{OUTPUT_DIR} already exists. Refusing to overwrite it."
       )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=False)

    for name, indices in CONFIGURATIONS.items():
        x_train = [
            [extract_features(r["question"], r["text"])[i] for i in indices]
            for r in train
        ]
        y_train = [r["label"] for r in train]

        model = LogisticReranker()
        model.fit(x_train, y_train)

        mrr, per_question = grouped_mrr(model, dev, indices)

        checkpoint = OUTPUT_DIR / f"task3_reranker_{name}.npz"
        model.save(checkpoint)

        results[name] = {
            "feature_names": [FEATURE_NAMES[i] for i in indices],
            "validation_mrr_at_5": mrr,
            "per_question": per_question,
            "checkpoint": checkpoint.name,
            "checkpoint_sha256": sha256(checkpoint),
        }

        print(f"{name}: validation MRR@5 = {mrr:.4f}")

    selected = max(
        results,
        key=lambda name: (
            results[name]["validation_mrr_at_5"],
            name == "full_features",
        ),
    )

    selection = {
        "experiment": "task3_reconstructed_annotation_model_selection",
        "metric": "mean per-question MRR@5",
        "selected_configuration": selected,
        "selection_rule": "Highest validation MRR@5; full_features wins exact ties.",
        "training_pairs": len(train),
        "validation_labelled_candidates": 15,
        "validation_unlabelled_candidates": 10,
        "validation_ranking_includes_unlabelled_candidates": True,
        "configurations": results,
        "warning": (
            "Reconstructed annotations; only three validation questions. "
            "Validation MRR is a small-sample selection signal."
        ),
    }

    (OUTPUT_DIR / "model_selection.json").write_text(
        json.dumps(selection, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    training_manifest = {
        "experiment": "task3_reconstructed_annotation_training",
        "annotation_provenance": annotation_manifest["warning"],
        "annotation_source_sha256": EXPECTED_SOURCE_HASH,
        "annotation_backup_sha256": EXPECTED_SOURCE_HASH,
        "reconstructed_draft_sha256": draft_hash,
        "training_pairs": len(train),
        "training_positive": 137,
        "training_negative": 187,
        "training_questions": sorted({r["question_id"] for r in train}),
        "training_families": sorted(train_families),
        "validation_questions": sorted({r["question_id"] for r in dev}),
        "validation_families": sorted(dev_families),
        "validation_labelled_candidates": 15,
        "validation_unlabelled_candidates": 10,
        "validation_used_for_weight_fitting": False,
        "public_evaluation_used_for_weight_fitting": False,
        "selected_configuration": selected,
        "model_parameters": {
            "algorithm": "NumPy logistic regression",
            "learning_rate": 0.05,
            "epochs": 1200,
            "l2": 0.01,
        },
        "artifacts": results,
        "public_evaluation_completed": False,
        "limitations": [
            "Annotations are reconstructed, not the original 83 labels.",
            "Validation provenance is mixed.",
            "Validation contains only three questions.",
            "Ten unlabelled validation candidates are ranked but not treated as negatives.",
            "Lexical features do not establish semantic legal relevance.",
        ],
    }

    (OUTPUT_DIR / "training_manifest.json").write_text(
        json.dumps(training_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\nRECONSTRUCTED EXPERIMENT COMPLETE")
    print(f"Selected configuration: {selected}")
    print(f"New artifacts: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
