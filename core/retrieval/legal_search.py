"""Local full-corpus sparse, dense-vector and hybrid retrieval for Task 2."""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)


@dataclass(frozen=True)
class Passage:
    passage_id: str
    document_id: str
    version_id: str
    text: str
    start: int
    end: int
    page_range: list[int] | None
    metadata: dict

    @property
    def source_ref(self) -> str:
        return f"vaidh://public/{self.document_id}/{self.version_id}/text#char={self.start}:{self.end}"


def _tokens(text: str) -> list[str]:
    return [x.casefold() for x in TOKEN_RE.findall(text)]


def _bucket(token: str, size: int = 2048) -> int:
    return int.from_bytes(hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest(), "little") % size


class LegalSearch:
    """Indexes all supplied passages. Dense is a hashed subword vector baseline."""
    def __init__(self, passages: list[Passage], record_count: int, source_words: int):
        self.passages = passages
        self.record_count = record_count
        self.source_words = source_words
        self.doc_tokens = [_tokens(p.text) for p in passages]
        self.term_frequencies = [Counter(tokens) for tokens in self.doc_tokens]
        self.lengths = [len(t) for t in self.doc_tokens]
        self.avgdl = sum(self.lengths) / max(1, len(self.lengths))
        df = Counter()
        for tokens in self.doc_tokens:
            df.update(set(tokens))
        self.idf = {term: math.log(1 + (len(passages) - freq + 0.5) / (freq + 0.5)) for term, freq in df.items()}
        self.vectors = [self._dense_vector(p.text) for p in passages]

    @classmethod
    def from_files(cls, corpus_path: Path, passages_path: Path) -> "LegalSearch":
        records = [json.loads(line) for line in Path(corpus_path).read_text(encoding="utf-8").splitlines() if line.strip()]
        metadata = {r["document_id"]: {k: r.get(k) for k in ("title", "court", "decision_date", "document_type", "language", "text_sha256", "original_pdf", "page_map", "metadata_status")} for r in records}
        rows = [json.loads(line) for line in Path(passages_path).read_text(encoding="utf-8").splitlines() if line.strip()]
        passages = [Passage(x["passage_id"], x["document_id"], x.get("version_id", "source"), x["text"], x["offset_start"], x["offset_end"], x.get("page_range"), metadata.get(x["document_id"], {})) for x in rows]
        return cls(passages, len(records), sum(len(r["text"].split()) for r in records))

    def _dense_vector(self, text: str) -> dict[int, float]:
        """Deterministic compact dense representation; token and character n-grams."""
        words = _tokens(text)
        counts: dict[int, float] = defaultdict(float)
        for word in words:
            counts[_bucket("w:" + word)] += 1.0
            padded = f"^{word}$"
            for n in (3, 4):
                for i in range(max(0, len(padded) - n + 1)):
                    counts[_bucket(f"c{n}:" + padded[i:i+n])] += 0.25
        norm = math.sqrt(sum(v * v for v in counts.values())) or 1.0
        return {k: v / norm for k, v in counts.items()}

    @staticmethod
    def _allowed(p: Passage, filters: dict | None) -> bool:
        f = filters or {}
        if f.get("court") and p.metadata.get("court") != f["court"]:
            return False
        if f.get("decision_date_to") and (not p.metadata.get("decision_date") or p.metadata["decision_date"] > f["decision_date_to"]):
            return False
        if f.get("document_type") and p.metadata.get("document_type") != f["document_type"]:
            return False
        return True

    def _bm25_scores(self, query: str, indices: list[int]) -> dict[int, float]:
        q = _tokens(query)
        scores = {}
        for i in indices:
            counts = self.term_frequencies[i]; dl = self.lengths[i]; score = 0.0
            for term in q:
                tf = counts[term]
                if tf:
                    score += self.idf.get(term, 0.0) * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * dl / max(1, self.avgdl)))
            scores[i] = score
        return scores

    def _dense_scores(self, query: str, indices: list[int]) -> dict[int, float]:
        q = self._dense_vector(query)
        return {i: sum(v * self.vectors[i].get(k, 0.0) for k, v in q.items()) for i in indices}

    def search(self, query: str, method: str = "hybrid", filters: dict | None = None, limit: int = 5) -> list[dict]:
        indices = [i for i, p in enumerate(self.passages) if self._allowed(p, filters)]
        sparse, dense = self._bm25_scores(query, indices), self._dense_scores(query, indices)
        if method == "sparse":
            indices = [i for i in indices if sparse[i] > 0]
            order = sorted(indices, key=lambda i: (-sparse[i], self.passages[i].passage_id))
        elif method == "dense":
            indices = [i for i in indices if dense[i] > 0]
            order = sorted(indices, key=lambda i: (-dense[i], self.passages[i].passage_id))
        elif method == "hybrid":
            indices = [i for i in indices if sparse[i] > 0 or dense[i] > 0]
            sr = {i: rank for rank, i in enumerate(sorted(indices, key=lambda i: (-sparse[i], self.passages[i].passage_id)), 1)}
            dr = {i: rank for rank, i in enumerate(sorted(indices, key=lambda i: (-dense[i], self.passages[i].passage_id)), 1)}
            fused = {i: 1/(60+sr[i]) + 1/(60+dr[i]) for i in indices}
            order = sorted(indices, key=lambda i: (-fused[i], self.passages[i].passage_id))
        else:
            raise ValueError("method must be sparse, dense or hybrid")
        return [{"rank": rank, "method": method, "score": (sparse[i] if method == "sparse" else dense[i] if method == "dense" else fused[i]), "sparse_score": sparse[i], "dense_score": dense[i], "passage": self.passages[i]} for rank, i in enumerate(order[:limit], 1)]

    def coverage(self) -> dict[str, int]:
        return {"records": self.record_count, "words": self.source_words, "passages": len(self.passages)}
