import json
import hashlib
from pathlib import Path

DATA = Path("data")
SOURCE = DATA / "task3_annotation_candidates.json"
BACKUP = DATA / "task3_annotation_candidates_pre_reannotation_backup.json"
OUTPUT = DATA / "task3_annotation_candidates_reannotated_draft.json"
MANIFEST = DATA / "task3_reannotation_manifest.json"

# Stop rather than overwrite anything.
if OUTPUT.exists() or MANIFEST.exists():
    raise SystemExit("STOP: Draft or manifest already exists. Nothing changed.")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

if not SOURCE.exists() or not BACKUP.exists():
    raise SystemExit("STOP: Source or backup file missing.")

if sha(SOURCE) != sha(BACKUP):
    raise SystemExit("STOP: Source and backup differ. Nothing changed.")

data = json.loads(SOURCE.read_text(encoding="utf-8"))

# Positive training ranks. All other ranks in each question are labelled 0.
positive = {
    "TQ01": {1},
    "TQ02": {1, 44},
    "TQ03": {1, 2, 3, 4, 9, 346, 2140, 2212},
    "TQ04": {1, 3, 8, 15, 47, 50, 52, 131, 166, 327, 505, 1037, 2624},
    "TQ05": {1,2,3,4,5,6,7,8,9,10,11,12,13,15,16,17,18,19,20,21,22,24,25,26,27,28,29,30,32,33,34,36,37,39,40,43,45,46,48,52,53,54,56,57,58,62,80,88,106,117,132,136,139,169,188,218,350,451,544,621,801,905,1090,1246,1566,1814,3268,3543,4887},
    "TQ06": {1, 2, 176},
    "TQ07": {1, 4, 5, 7, 8, 10, 13, 19, 22, 27, 41, 43, 80, 971},
    "TQ08": {1, 3, 4, 8, 10, 12, 25, 31, 49},
    "TQ09": {1, 4, 6, 7, 11, 12, 14, 649},
    "TQ10": {1, 2, 5, 7, 8, 31, 33, 38, 377, 2300},
}

# Recovered/reconstructed validation labels, keyed by question and rank.
validation = {
    "VQ01": {1: 1, 2: 1, 3: 0, 4: 1, 5: 1, 6: 1},
    "VQ02": {1: 1, 2: 1, 3: 1, 6: 0, 7: 0, 9: 1},
    "VQ03": {1: 1, 2: 1, 7: 0},
}

seen_questions = set()
training_count = 0
validation_count = 0
positive_count = 0
negative_count = 0

for q in data:
    qid = q["question_id"]
    seen_questions.add(qid)
    candidates = q["candidates"]

    ranks = [c["rank"] for c in candidates]
    if len(ranks) != len(set(ranks)):
        raise SystemExit(f"STOP: Duplicate candidate ranks in {qid}.")

    if qid in positive:
        positives = positive[qid]
        available = set(ranks)

        if not positives.issubset(available):
            raise SystemExit(
                f"STOP: Missing expected positive ranks in {qid}: "
                f"{sorted(positives - available)}"
            )

        for c in candidates:
            c["label"] = 1 if c["rank"] in positives else 0
            training_count += 1
            if c["label"] == 1:
                positive_count += 1
            else:
                negative_count += 1

    elif qid in validation:
        labels = validation[qid]
        available = set(ranks)

        if not set(labels).issubset(available):
            raise SystemExit(f"STOP: Validation ranks missing in {qid}.")

        for c in candidates:
            if c["rank"] in labels:
                c["label"] = labels[c["rank"]]
                validation_count += 1

    else:
        raise SystemExit(f"STOP: Unexpected question ID: {qid}")

expected = set(positive) | set(validation)
if seen_questions != expected:
    raise SystemExit(
        f"STOP: Question IDs differ. Found: {sorted(seen_questions)}"
    )

if training_count != 324 or validation_count != 15:
    raise SystemExit(
        f"STOP: Unexpected counts: training={training_count}, "
        f"validation={validation_count}"
    )

# Save to new paths only.
OUTPUT.write_text(
    json.dumps(data, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8"
)

manifest = {
    "description": "Reconstructed Task 3 annotation draft",
    "date": "2026-12-23",
    "source_file": str(SOURCE),
    "source_sha256": sha(SOURCE),
    "backup_file": str(BACKUP),
    "backup_sha256": sha(BACKUP),
    "output_file": str(OUTPUT),
    "training_candidates_labelled": training_count,
    "training_positive": positive_count,
    "training_negative": negative_count,
    "validation_labels_present": validation_count,
    "validation_labels_explicitly_recovered": 3,
    "validation_labels_reconstructed": 12,
    "validation_candidates_left_unlabelled": 10,
    "warning": (
        "These are reconstructed/reviewed annotations, not the original "
        "68 training labels. Validation provenance is mixed."
    ),
    "training_question_ids": sorted(positive),
    "validation_question_ids": sorted(validation),
}

MANIFEST.write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
    encoding="utf-8"
)

print("DRAFT CREATED SUCCESSFULLY")
print("File:", OUTPUT)
print("Manifest:", MANIFEST)
print("Training candidates labelled:", training_count)
print("Training positives:", positive_count)
print("Training negatives:", negative_count)
print("Validation labels:", validation_count)
print("Validation candidates still unlabelled:", 25 - validation_count)
print("Original source and backup were not modified.")
