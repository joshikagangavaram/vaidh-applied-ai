"""Public Task 3 evaluation using the frozen Task 2 Hybrid top-20 pool."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config.paths import student_pack_root
from config.settings import Settings
from core.reranking.features import FEATURE_NAMES, extract_features
from core.reranking.model import LogisticReranker
from core.retrieval.legal_search import LegalSearch
from core.retrieval.task2_inputs import petition_question

PACK = student_pack_root()
MODEL_DIR = ROOT / "artifacts" / "task3_reconstructed_experiment"

CONFIGURATIONS = {
    "full_features": list(range(len(FEATURE_NAMES))),
    "without_bigram_overlap": [
        i for i, name in enumerate(FEATURE_NAMES)
        if name != "bigram_coverage"
    ],
}


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def unique_documents(results: list[dict], limit: int = 5) -> list[dict]:
    output = []
    seen = set()

    for item in results:
        document_id = item["passage"].document_id

        if document_id in seen:
            continue

        seen.add(document_id)
        output.append(item)

        if len(output) == limit:
            break

    return output


def metrics(results: list[dict], relevant: set[str]) -> dict:
    ranked = unique_documents(results, 5)
    ranked_ids = [item["passage"].document_id for item in ranked]

    relevant_found = [doc for doc in ranked_ids if doc in relevant]

    reciprocal_rank = 0.0
    for rank, document_id in enumerate(ranked_ids, 1):
        if document_id in relevant:
            reciprocal_rank = 1.0 / rank
            break

    recall = len(set(relevant_found)) / max(1, len(relevant))

    return {
        "mrr_at_5": reciprocal_rank,
        "recall_at_5": recall,
        "top_5_document_ids": ranked_ids,
    }


def serialize(item: dict, reranker_score: float | None = None) -> dict:
    passage = item["passage"]

    result = {
        "document_id": passage.document_id,
        "passage_id": passage.passage_id,
        "offset_start": passage.start,
        "offset_end": passage.end,
        "retrieval_score": item.get("score"),
        "source_ref": passage.source_ref,
        "text": passage.text,
    }

    if reranker_score is not None:
        result["reranker_score"] = reranker_score

    return result


def rerank(model, indices: list[int], question: str, candidates: list[dict]) -> list[dict]:
    if not candidates:
        return []

    feature_matrix = np.asarray([
        [
            extract_features(question, item["passage"].text)[i]
            for i in indices
        ]
        for item in candidates
    ])

    scores = model.predict_proba(feature_matrix)

    ranked = sorted(
        zip(candidates, scores),
        key=lambda pair: (
            -float(pair[1]),
            pair[0]["passage"].document_id,
            pair[0]["passage"].passage_id,
        ),
    )

    return [
        {"passage": item["passage"], "score": item.get("score"),
         "reranker_score": float(score)}
        for item, score in ranked
    ]


def main() -> int:
    settings = Settings.from_env()

    query_path = PACK / "data/evaluation/retrieval_queries.jsonl"
    reference_path = PACK / "data/evaluation/retrieval_reference_passages.jsonl"
    corpus_path = PACK / "data/clean_corpus/documents.jsonl"
    passage_path = settings.data_dir / "legal_passages.jsonl"

    for path in (query_path, reference_path, corpus_path, passage_path):
        if not path.exists():
            raise FileNotFoundError(f"Required evaluation input missing: {path}")

    manifest_path = MODEL_DIR / "training_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(manifest_path)

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    if manifest.get("public_evaluation_used_for_weight_fitting") is not False:
        raise ValueError("Checkpoint manifest does not confirm public-evaluation isolation.")

    models = {}
    checkpoint_hashes = {}

    for name, indices in CONFIGURATIONS.items():
        checkpoint = MODEL_DIR / f"task3_reranker_{name}.npz"

        if not checkpoint.exists():
            raise FileNotFoundError(checkpoint)

        actual_hash = sha256(checkpoint)
        expected_hash = manifest["artifacts"][name]["checkpoint_sha256"]

        if actual_hash != expected_hash:
            raise ValueError(
                f"Checkpoint hash mismatch for {name}. "
                "The frozen model may have changed."
            )

        models[name] = LogisticReranker.load(checkpoint)
        checkpoint_hashes[name] = actual_hash

    queries = read_jsonl(query_path)
    reference_rows = read_jsonl(reference_path)

    references = {
        row["query_id"]: {
            passage["document_id"]
            for passage in row["relevant_passages"]
        }
        for row in reference_rows
    }

    if len(queries) != 10:
        raise ValueError(f"Expected 10 public queries, found {len(queries)}")

    petition_path = PACK / "data/matters/matter-a/petition.pdf"
    petition_q, petition_found = petition_question(petition_path)

    if not petition_found:
        raise RuntimeError(
            "Q10 petition issue text was not found; refusing to fabricate Q10."
        )

    search = LegalSearch.from_files(corpus_path, passage_path)

    cases = []

    for query in queries:
        query_id = query["query_id"]

        if query_id not in references or not references[query_id]:
            raise ValueError(f"Missing positive reference documents for {query_id}")

        question = petition_q if query_id == "Q10" else query["question"]

        filters = {
            "court": query.get("court"),
            "decision_date_to": query.get("decision_date_to"),
            "document_type": query.get("document_type"),
        }

        # Exactly the same Hybrid retrieval method, filters and top-20 pool
        # as Task 2. No reference passages are inserted into the pool.
        candidates = search.search(question, "hybrid", filters, 20)

        baseline_metrics = metrics(candidates, references[query_id])

        model_results = {}

        for name, model in models.items():
            ranked = rerank(
                model,
                CONFIGURATIONS[name],
                question,
                candidates,
            )

            model_metrics = metrics(ranked, references[query_id])

            model_results[name] = {
                **model_metrics,
                "top_5": [
                    serialize(
                        item,
                        item.get("reranker_score"),
                    )
                    for item in unique_documents(ranked, 5)
                ],
            }

        cases.append({
            "query_id": query_id,
            "question": question,
            "petition_derived": query_id == "Q10",
            "filters": filters,
            "candidate_count": len(candidates),
            "candidate_pool": [
                serialize(item) for item in candidates
            ],
            "relevant_document_ids": sorted(references[query_id]),
            "hybrid_baseline": {
                **baseline_metrics,
                "top_5": [
                    serialize(item)
                    for item in unique_documents(candidates, 5)
                ],
            },
            "rerankers": model_results,
        })

        print(
            f"{query_id}: "
            f"Hybrid MRR={baseline_metrics['mrr_at_5']:.4f} | "
            + " | ".join(
                f"{name} MRR={model_results[name]['mrr_at_5']:.4f}"
                for name in CONFIGURATIONS
            )
        )

    methods = ["hybrid_baseline", *CONFIGURATIONS]
    aggregate = {}

    for method in methods:
        if method == "hybrid_baseline":
            values = [case[method] for case in cases]
        else:
            values = [case["rerankers"][method] for case in cases]

        aggregate[method] = {
            "mean_mrr_at_5": sum(x["mrr_at_5"] for x in values) / len(values),
            "mean_recall_at_5": sum(x["recall_at_5"] for x in values) / len(values),
        }

    selected = manifest["selected_configuration"]

    output = {
        "experiment": "task3_public_reranker_evaluation",
        "metric": "MRR@5 and Recall@5",
        "reference_policy": (
            "Known positive document anchors from supplied references; "
            "reference coverage is non-exhaustive."
        ),
        "candidate_generation": {
            "method": "hybrid",
            "limit": 20,
            "same_filters_as_task2": True,
            "reference_documents_inserted": False,
            "graph_enabled": False,
        },
        "deduplication": "Distinct document_id before top-5 metrics.",
        "selected_configuration": selected,
        "checkpoint_sha256": checkpoint_hashes,
        "aggregate": aggregate,
        "cases": cases,
        "public_evaluation_used_for_weight_fitting": False,
    }

    target = MODEL_DIR / "task3_reconstructed_public_evaluation.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(output, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("\nAGGREGATE RESULTS")
    print(json.dumps(aggregate, indent=2))
    print(f"\nSelected configuration: {selected}")
    print(f"Saved: {target}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
