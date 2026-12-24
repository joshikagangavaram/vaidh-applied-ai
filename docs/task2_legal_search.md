# Task 2 — Legal Search and Knowledge Graph

## Implementation

`core/retrieval/legal_search.py` loads the 6,178 Task 1 passage chunks and metadata from the original 244-record `data/clean_corpus/documents.jsonl`. It checks coverage as 244 records and 1,000,000 whitespace-delimited source words. Source text is not cleaned or edited. Each indexed passage retains `document_id`, `passage_id`, version, zero-based document-global Unicode character offsets, page map and a source reference.

- Sparse search uses BM25 with filtered candidate sets.
- Dense search uses normalized 2,048-dimensional hashed word plus character 3/4-gram vectors and cosine similarity. This is a reproducible local vector baseline, not a pretrained semantic model; it has weak paraphrase/generalization ability and is a mandatory-quality limitation.
- Hybrid combines sparse and dense rankings with reciprocal rank fusion (k=60). All three use the same question and court/date/type filters.
- The Legal Research UI loads the corpus index on request so ordinary navigation stays responsive. It shows the three ranked lists, query controls, ten-case score tables, a petition-derived question and source links. It checks Client A's petition locally for the issue before enabling its fixed question; petition text and Client B data are not indexed or sent outside the app.
- The short answer selects sentences from retrieved evidence and links their source passages. It labels possible support and limiting passages using transparent phrase rules, not a legal model. It can miss counterarguments or mislabel a passage; verify the linked text. It reports insufficient evidence if it finds no sufficiently long evidence sentence.

## Evaluation

Run `python scripts/evaluate_task2_search.py`. It writes complete per-case results, ranked passage IDs/offsets, query filters, aggregate scores, error examples and graph comparisons to `artifacts/task2_search_evaluation.json`. The metric is MRR@5. Matching uses distinct retrieved `document_id` values and the known positive document IDs in the supplied reference file; the reference set is explicitly non-exhaustive. Q10 uses the same checked, petition-derived question across Sparse, Dense and Hybrid. Candidate references are scoring-only and are never inserted into retrieval results.

Latest run: 10 supplied cases, full 244-record / 1,000,000-word coverage, 6,178 passages. Sparse MRR@5 = 0.8333; Dense = 0.5533; Hybrid = 0.8167. These are measured outputs of the local hashed-vector implementation, not a trained/pretrained embedding benchmark. Q01, Q02 and Q10 have known-positive misses for one or more methods; errors and actual per-query orders are in the JSON artifact. The positive anchors are not exhaustive labels, so a reported miss can still be relevant.

Filters apply before ranking. A date cutoff excludes records with absent or later dates; court filters exclude records without a court. Q09 requests only `statutory_extract` and has no court/date filter. Statutory extracts in the source have null court and date metadata. Supplied judgment metadata is marked `as_supplied_not_independently_verified`; a metadata filter can therefore reduce recall.

## Public graph

`core/knowledge_graph/legal_graph.py` builds one graph from 11 public records: nine judgments selected from the public query/reference cases and the Contract Act and Arbitration Act statutory extracts. Edges are citation links to Section 74/73/56 of the Contract Act or Sections 8/11 of the Arbitration Act. Each edge stores the exact source passage and offsets. It uses no inferred person-identity links. A path is returned only with at least two query-token overlaps, source evidence and a target passage; active filters apply to both path evidence and target.

The evaluation compares graph-off and graph-on Hybrid MRR@5 on Q01, Q09 and Q10 with their supplied filters held fixed. In the latest run all three returned no supported path and scores were unchanged: mean 0.7778 off and 0.7778 on. Q01's date cutoff excludes undated statute passages; Q09's statutory-only filter removes judgment source nodes; Q10's court filter excludes the statute's missing-court metadata. This is an unsuccessful retrieval result, not a hidden graph success. The same JSON artifact records a separate unfiltered Section 74 path demo and its supporting passages. In the UI, clear restrictive filters to inspect that path. Graph paths are evidence navigation aids, not proof of current law.

## Tests and reproduction

Run from `vaidh/`:

```powershell
python scripts/prepare_legal_passages.py
python scripts/evaluate_task2_search.py
python -m unittest discover -s tests -p "test_*.py" -v
streamlit run app.py --server.address 127.0.0.1
```

Tests cover all-method ranking, filter behavior, exact full-corpus source offsets, source references, 244/1,000,000 coverage, public/private indexing boundary, graph citation evidence, filter-respecting paths, petition-derived question stability and Q09 missing metadata/no-path behavior. No original student-pack file is modified. The corpus preparation command is only needed if the derived ignored `data/legal_passages.jsonl` file is absent; it refuses to overwrite the source corpus.

Remaining limitations: dense retrieval is a lexical hashed-vector baseline rather than pretrained semantic embeddings; answer balancing is heuristic; graph evaluation has no successful path under the three mandatory query filters, although the unfiltered path is reproducible; metadata is incomplete and supplied legal text is not certified as current law.
