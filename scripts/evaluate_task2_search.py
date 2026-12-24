"""Reproducible Task 2 MRR@5 evaluation for all ten supplied queries."""
from __future__ import annotations

import json
import sys
import time
import tracemalloc
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.knowledge_graph.legal_graph import LegalGraph
from core.retrieval.legal_search import LegalSearch
from core.retrieval.task2_inputs import petition_question
from config.paths import student_pack_root
from config.settings import Settings

PACK = student_pack_root()


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def reciprocal_rank(results: list[dict], relevant: set[str]) -> float:
    seen = set()
    for item in results:
        doc = item["passage"].document_id if "passage" in item else item["document_id"]
        if doc in seen:
            continue
        seen.add(doc)
        if len(seen) > 5:
            break
        if doc in relevant:
            return 1 / len(seen)
    return 0.0


def unique_documents(results: list[dict], limit: int = 5) -> list[dict]:
    out, seen = [], set()
    for item in results:
        doc = item["passage"].document_id if "passage" in item else item["document_id"]
        if doc in seen:
            continue
        seen.add(doc)
        out.append(item)
        if len(out) == limit:
            break
    return out


def serialize(item: dict) -> dict:
    p = item["passage"]
    return {"rank": item.get("rank"), "document_id": p.document_id, "passage_id": p.passage_id, "offset_start": p.start, "offset_end": p.end, "score": item.get("score"), "source_ref": p.source_ref, "text": p.text}


def main() -> int:
    tracemalloc.start()
    benchmark_start = time.perf_counter()
    settings = Settings.from_env()
    search = LegalSearch.from_files(PACK / "data/clean_corpus/documents.jsonl", settings.data_dir / "legal_passages.jsonl")
    queries = read_jsonl(PACK / "data/evaluation/retrieval_queries.jsonl")
    refs = {x["query_id"]: {p["document_id"] for p in x["relevant_passages"]} for x in read_jsonl(PACK / "data/evaluation/retrieval_reference_passages.jsonl")}
    petition_q, petition_found = petition_question(PACK / "data/matters/matter-a/petition.pdf")
    if not petition_found:
        raise RuntimeError("Q10 petition issue text was not found; refusing to score a fabricated Q10 prompt.")
    cases = []
    for q in queries:
        question = petition_q if q["query_id"] == "Q10" else q["question"]
        filters = {"court": q.get("court"), "decision_date_to": q.get("decision_date_to"), "document_type": q.get("document_type")}
        methods = {}
        for method in ("sparse", "dense", "hybrid"):
            found = search.search(question, method, filters, 20)
            methods[method] = {"mrr_at_5": reciprocal_rank(found, refs[q["query_id"]]), "top_5": [serialize(x) for x in unique_documents(found)], "candidate_count": len(found)}
        cases.append({"query_id": q["query_id"], "question": question, "petition_derived": q["query_id"] == "Q10", "filters": filters, "relevant_document_ids": sorted(refs[q["query_id"]]), "methods": methods})
    aggregate = {m: sum(c["methods"][m]["mrr_at_5"] for c in cases) / len(cases) for m in ("sparse", "dense", "hybrid")}
    graph = LegalGraph(search)
    graph_demo = graph.retrieve("What does Section 74 say about compensation for a penalty?")
    graph_cases = []
    for q in queries:
        if q["query_id"] not in {"Q01", "Q09", "Q10"}:
            continue
        question = petition_q if q["query_id"] == "Q10" else q["question"]
        filters = {"court": q.get("court"), "decision_date_to": q.get("decision_date_to"), "document_type": q.get("document_type")}
        base = search.search(question, "hybrid", filters, 5)
        gr = graph.retrieve(question, filters)
        on = [{"document_id": p.document_id} for p in gr["passages"]] + [{"document_id": x["passage"].document_id} for x in base]
        graph_cases.append({"query_id": q["query_id"], "question": question, "filters": filters, "graph_status": gr["status"], "path": gr["path"], "graph_evidence": [serialize({"passage": p}) for p in gr["passages"]], "graph_off_mrr_at_5": reciprocal_rank(base, refs[q["query_id"]]), "graph_on_mrr_at_5": reciprocal_rank(on, refs[q["query_id"]]), "graph_off_top5": [serialize(x) for x in unique_documents(base)], "graph_on_document_ids": [x["document_id"] if "document_id" in x else x["passage"].document_id for x in unique_documents(on)]})
    errors = [{"query_id": c["query_id"], "method": m, "mrr_at_5": c["methods"][m]["mrr_at_5"], "expected_document_ids": c["relevant_document_ids"], "top_5_document_ids": [x["document_id"] for x in c["methods"][m]["top_5"]]} for c in cases for m in ("sparse", "dense", "hybrid") if c["methods"][m]["mrr_at_5"] < 1.0]
    elapsed_seconds = time.perf_counter() - benchmark_start
    _, peak_memory_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    output = {
        "metric": "MRR@5",
        "matching": "first occurrence of each distinct document_id in returned passage order; known positive document IDs from supplied references",
        "coverage": search.coverage(),
        "dense_method": "deterministic 2048-dimensional hashed token and character 3/4-gram cosine vectors; no pretrained model",
        "aggregate_mrr_at_5": aggregate,
        "benchmark": {
            "total_elapsed_seconds": round(elapsed_seconds, 3),
            "peak_python_memory_mb": round(peak_memory_bytes / (1024 * 1024), 2),
            "memory_measurement": "tracemalloc peak Python allocations; not total process RAM"
        },
        "cases": cases,
        "error_examples": errors,
        "graph": {
            "record_ids": sorted(graph.nodes),
            "node_count": len(graph.nodes),
            "edge_count": len(graph.edges),
            "comparison": graph_cases,
            "graph_off_mean_mrr_at_5": sum(x["graph_off_mrr_at_5"] for x in graph_cases) / len(graph_cases),
            "graph_on_mean_mrr_at_5": sum(x["graph_on_mrr_at_5"] for x in graph_cases) / len(graph_cases),
            "unfiltered_path_demo": {
                "status": graph_demo["status"],
                "path": graph_demo["path"],
                "relation": graph_demo["relation"],
                "evidence": [serialize({"passage": p}) for p in graph_demo["passages"]]
            }
        }
    }
    target = settings.artifacts_dir / "task2_search_evaluation.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"coverage": output["coverage"], "aggregate_mrr_at_5": aggregate, "graph": output["graph"] | {"comparison": [{k:v for k,v in x.items() if k in ("query_id","graph_status","path","graph_off_mrr_at_5","graph_on_mrr_at_5")} for x in graph_cases]}}, ensure_ascii=False, indent=2))
    print(f"saved={target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
