"""Small source-backed public legal graph derived from selected corpus records."""
from __future__ import annotations

import re
from dataclasses import dataclass

from core.retrieval.legal_search import LegalSearch, Passage, _tokens

SECTION_RE = re.compile(r"\bsections?\s+(\d{1,3})\b|\bs\.\s*(\d{1,3})\b", re.I)
SELECTED = (
    "sc-796c056cd27c4167", "sc-7e4e483983b04ca5", "sc-2438a5933b0f5db1",
    "sc-efbf193a24e75f12", "sc-4c4284c9c3e39208", "sc-abaf0e20b5b849c1",
    "sc-8fcec41b4f558d04", "sc-cda23a965265eca6", "sc-ab2a746e4d3deaf9",
    "statute-contract-extract", "statute-arbitration-extract",
)


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    relation: str
    evidence: Passage


class LegalGraph:
    def __init__(self, search: LegalSearch):
        self.search = search
        self.nodes = set(SELECTED)
        self.edges: list[Edge] = []
        self._build()

    def _build(self) -> None:
        targets = {"74": "statute-contract-extract", "73": "statute-contract-extract", "56": "statute-contract-extract", "8": "statute-arbitration-extract", "11": "statute-arbitration-extract"}
        for p in self.search.passages:
            if p.document_id not in self.nodes or p.document_id.startswith("statute-"):
                continue
            for m in SECTION_RE.finditer(p.text):
                section = next((g for g in m.groups() if g), None)
                target = targets.get(section or "")
                if target:
                    self.edges.append(Edge(p.document_id, target, f"cites Section {section}", p))

    def retrieve(self, query: str, filters: dict | None = None, limit: int = 3) -> dict:
        qterms = set(_tokens(query))
        requested_sections = {x for match in SECTION_RE.finditer(query) for x in match.groups() if x}
        ranked = sorted(self.edges, key=lambda e: (0 if not requested_sections or e.relation.rsplit(" ", 1)[-1] in requested_sections else 1, -len(qterms & set(_tokens(e.evidence.text))), e.source, e.evidence.start))
        for edge in ranked:
            if requested_sections and edge.relation.rsplit(" ", 1)[-1] not in requested_sections:
                continue
            overlap = len(qterms & set(_tokens(edge.evidence.text)))
            if overlap < 2:
                break
            if not self.search._allowed(edge.evidence, filters):
                continue
            target_passages = [p for p in self.search.passages if p.document_id == edge.target and self.search._allowed(p, filters)]
            if not target_passages:
                continue
            target = max(target_passages, key=lambda p: len(qterms & set(_tokens(p.text))))
            return {"path": [edge.source, edge.target], "relation": edge.relation, "edge_evidence": edge.evidence, "passages": [edge.evidence, target], "status": "retrieved"}
        return {"path": [], "relation": None, "edge_evidence": None, "passages": [], "status": "no_supported_path"}

    def evaluate(self, query_rows: list[dict], refs: dict[str, set[str]]) -> list[dict]:
        rows = []
        for q in query_rows:
            result = self.retrieve(q["question"], {"court": q.get("court"), "decision_date_to": q.get("decision_date_to"), "document_type": q.get("document_type")})
            rows.append({"query_id": q["query_id"], "status": result["status"], "path": result["path"], "retrieved_document_ids": [p.document_id for p in result["passages"]], "relevant_document_ids": sorted(refs.get(q["query_id"], set())), "graph_hit": bool(refs.get(q["query_id"], set()) & {p.document_id for p in result["passages"]})})
        return rows
