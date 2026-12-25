# VAIDH — Task 5: Reliability, Privacy and Performance

## 1. Performance evaluation

The legal-search benchmark was run against the complete supplied corpus:
- 244 records
- 1,000,000 words
- 6,178 passages
- 10 public evaluation queries

A term-frequency caching optimization was evaluated using before-and-after benchmark snapshots.

| Metric | Before | After |
|---|---:|---:|
| Runtime | 201.597 s | 147.566 s |
| Peak Python allocations | 503.64 MB | 522.33 MB |
| Sparse MRR@5 | 0.8333 | 0.8333 |
| Dense MRR@5 | 0.5533 | 0.5533 |
| Hybrid MRR@5 | 0.8167 | 0.8167 |

Runtime improved by approximately 26.8%, while peak traced Python memory increased by approximately 3.7%. Retrieval quality remained unchanged. Memory is measured using tracemalloc and is not total process RAM.

Evidence:
- artifacts/task5_before_optimization.json
- artifacts/task5_after_optimization.json
- core/retrieval/legal_search.py

## 2. Reliability and failure recovery

The document-store integration tests verify:
- Exact and same-content duplicate detection.
- OCR-unavailable failure followed by successful retry.
- Preservation of the original PDF during OCR retry.
- Immutable document versions and prevention of overwrites.
- Preservation of older source versions.

The OCR retry test simulates an unavailable OCR operation and verifies recovery without modifying the original source.

## 3. Privacy and workspace isolation

Integration tests verify that:
- Client A can access its own document version.
- Client B cannot access Client A's private version.
- Unauthorized workspace access is rejected.
- Separate workspace scopes do not expose one another's documents.

## 4. Source integrity

The supplied student-pack manifest integrity test passed, checking that source files remain consistent with their expected hashes and sizes.

## 5. Graph retrieval observation

For Q01, Q09 and Q10, graph-off and graph-on mean MRR@5 were both 0.7778. No ranking improvement was observed for these three queries. The benchmark also recorded a supported Section 74 citation path in its unfiltered graph demonstration. Graph retrieval should therefore be treated as supplementary evidence, not as a demonstrated ranking improvement.

## 6. Test results

- Full test suite: 36 passed, 1 skipped.
- Task 2 search and graph tests after optimization: 6 passed.
- Document-store and source-integrity integration tests: 5 passed.

The skipped test is retained as reported by pytest; it is not counted as a pass.

## 7. Limitations

- Peak Python memory is not equivalent to total process RAM.
- Graph comparison covers three selected queries.
- OCR recovery is tested through a simulated unavailable/retry condition.
- Search quality results apply to the supplied evaluation queries and corpus; they do not establish general legal accuracy.
- The optimization trades a modest increase in traced memory for lower runtime.

## Conclusion

The evaluated optimization reduced full-corpus benchmark runtime while preserving measured retrieval quality. Document-store tests passed for retry recovery, immutable versioning, workspace isolation, duplicate handling and source integrity. The results and limitations are retained as reproducible project artifacts.
