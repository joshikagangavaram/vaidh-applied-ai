import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config.settings import Settings
from config.paths import student_pack_root
from core.retrieval.legal_search import LegalSearch

PACK = student_pack_root()
SETTINGS = Settings.from_env()

TRAIN_QUESTIONS = [
    ("TQ01", "family-c571e9f6cbbf53eb", "How is the term appropriate authority defined under Rule 2(1) of the Punjab Civil Services (Premature Retirement) Rules, 1975?"),
    ("TQ02", "family-c571e9f6cbbf53eb", "What restriction does Section 115(7) place on changing service conditions of employees transferred during state reorganisation?"),
    ("TQ03", "family-33e1f2303dc90777", "Why must the dignity and authority of statutory appellate bodies exercising quasi-judicial functions be protected?"),
    ("TQ04", "family-33e1f2303dc90777", "What does the judgment say about advocates using strikes and court boycotts to influence proceedings?"),
    ("TQ05", "family-8af613e8043afb21", "Can a company be prosecuted for an offence prescribing mandatory imprisonment together with a fine?"),
    ("TQ06", "family-8af613e8043afb21", "How does Section 11 of the Indian Penal Code define person in relation to corporate criminal liability?"),
    ("TQ07", "family-944b723c7f066c92", "Which forum has jurisdiction over claims for salary arrears connected with an insurer's controlled business?"),
    ("TQ08", "family-944b723c7f066c92", "Does the Life Insurance Tribunal have jurisdiction to determine whether an employee's service was terminated under Clause 3(2) of the Ordinance?"),
    ("TQ09", "family-4e655fc38bcb1296", "When is a sale requiring registration considered complete under the majority judgment?"),
    ("TQ10", "family-4e655fc38bcb1296", "What does Section 47 of the Registration Act determine about the effective date of a registered document?"),
]

DEV_QUESTIONS = [
    ("VQ01", "family-61f4da31d9d2d326", "Does sales tax collected from purchasers of foreign liquor form part of the dealer's taxable turnover?"),
    ("VQ02", "family-61f4da31d9d2d326", "In what capacity does the seller collect tax under Section 21-A of the Madras Prohibition Act?"),
    ("VQ03", "family-d978821fc08970e4", "Is acceptance by the authorities necessary to bring a contract to an end when the contractor has communicated its closure?"),
]

def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def main():
    splits = {
        row["document_id"]: row
        for row in read_jsonl((next(PACK.rglob("splits.jsonl"))))
    }

    search = LegalSearch.from_files(
        PACK / "data/clean_corpus/documents.jsonl",
        SETTINGS.data_dir / "legal_passages.jsonl",
    )

    output = []
    for split_name, questions in (("train", TRAIN_QUESTIONS), ("dev", DEV_QUESTIONS)):
        for qid, family, question in questions:
            found = search.search(question, "hybrid", {}, 6178)
            candidates = []

            for rank, item in enumerate(found, 1):
                p = item["passage"]
                split = splits.get(p.document_id, {}).get("split")
                actual_family = splits.get(p.document_id, {}).get("case_family_id")

                # Only retain candidates from the intended split and family.
                if split != split_name or actual_family != family:
                    continue

                candidates.append({
                    "rank": rank,
                    "passage_id": p.passage_id,
                    "document_id": p.document_id,
                    "case_family_id": actual_family,
                    "offset_start": p.start,
                    "offset_end": p.end,
                    "score": item.get("score"),
                    "text": p.text,
                    "label": None,
                    "reason": "",
                })

            output.append({
                "question_id": qid,
                "question": question,
                "split": split_name,
                "case_family_id": family,
                "candidates": candidates,
            })

            print(f"{qid}: {len(candidates)} candidates from intended {split_name} family")

    target = ROOT / "data" / "task3_annotation_candidates.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved: {target}")
    print("Review every candidate before assigning labels.")

if __name__ == "__main__":
    main()
