# Task 1 — Document Intelligence

## Scope and official requirement mapping

This implementation covers only Task 1. It does not implement legal search, passage ranking, graph retrieval, evidence decisions, meeting role classification, or performance optimization. The official Task 1 text is on assignment page 2.

| Official requirement | Component | Test/evidence | Status |
|---|---|---|---|
| Process only English Contract Act viewer page 31, Hindi Contract Act page 2, English and Hindi controlled scan page 1, and all five one-page client PDFs. | `core.document_processing.catalog`, `processor`, `service`; Document Intelligence page and `scripts/ingest_task1_samples.py` | Real sample run ingested 4 specified public page selections + 5 client PDFs; Hindi duplicate was detected and skipped. | Native extraction complete; both scanned pages persisted as `ocr_unavailable` because local Tesseract is absent. |
| Native text extraction or OCR, compare to visible page, preserve amounts, dates and negation; switch method where needed. | `processor.py`, `ocr.py`; UI source preview and per-page OCR retry | Synthetic page tests verify native extraction, OCR decision, success and failure states; UI retains original page image and extracted text. | OCR adapter implemented; live OCR remains blocked by missing engine/language packs. |
| Extract names, dates, amounts and legal references; exact source opens from entity. | `entities.py`, `models.py`, Document Intelligence entity inspector | Exact text/span and page reference test; one checked reference-text entity evaluation in `scripts/evaluate_task1_entities.py`. | Implemented as conservative local rules; no model/confidence score. PERSON detection is cue-based and limited. |
| Preserve identity, shared/public or client scope, original/corrected copies and duplicate identity under alternate filename. | `store.py`, `service.py`, sample catalog and UI version history | Exact duplicate, normalized same-content, different-content, v1/v2 preservation and A/B isolation tests. Real run recognized the Hindi copy. | Implemented and tested. |
| Split the supplied 244-record/1,000,000-word library without recleaning, retain IDs and character positions, map statute pages, link judgments to supplied text. | `passages.py`, `corpus.py`, Document Intelligence “Prepare public legal library passages”, `scripts/prepare_legal_passages.py` | Unit test verifies document-global offsets/page map; real run generated 6,178 passages from 244 records and 1,000,000 words. | Implemented. Output is a separate ignored local JSONL file. |
| Old source links keep opening original after corrected reply selected. | Immutable version storage and version selector | Integration test verifies v1 bytes/text remain unchanged after v2; UI labels older/current versions and uses version-addressed source URIs. | Implemented and tested. |
| Measure OCR or entity extraction with a checked sample; report sample size, score and a limitation. | `scripts/evaluate_task1_entities.py` | Latest checked subset: English and Hindi reference texts, four expected AMOUNT tags: TP=4, FP=0, FN=0, precision/recall/F1=1.000. | Narrow entity check only; not an OCR score and not representative of names/dates/legal-reference coverage. |

## Architecture

- `processor.py` validates file signature/extension and size, detects encrypted/malformed/empty files, extracts each requested page, and records a page row even when OCR fails. Physical page numbering is 1-based.
- Native text is retained when usable. Image/vector pages with no text and explicitly retried pages go through `TesseractOcr`. Language labels map English to `eng` and Hindi to `hin`. Rendering has a pixel ceiling to limit memory use.
- `entities.py` uses deterministic regular expressions for amounts, dates, Section/Act references, names following person/role cues and common organization suffixes. It preserves exact match text and Python Unicode code-point offsets. Rules supply no calibrated confidence, so confidence is `null`.
- `passages.py` uses deterministic bounded chunks with overlap and stable SHA-256 IDs. PDF offsets are page-local; corpus offsets are document-global, zero-based and end-exclusive. Supplied statutory page-map ranges are carried to passage page ranges.
- `store.py` keeps SQLite metadata and copied immutable PDF versions under `vaidh/data/documents/<scope>/<document>/<version>.pdf`. Scope is mandatory in every read and duplicate query. Cross-scope duplicate checks are intentionally not performed.
- Exact file duplicates compare source SHA-256 before PDF parsing. Same normalized extracted content uses NFKC and whitespace collapse while preserving case and punctuation. There is no fuzzy similarity threshold. OCR-incomplete pages do not produce a normalized-content fingerprint.
- Uploading a different file as a new version requires selecting the existing logical document. Version IDs and page source references remain stable; no original source file is overwritten.
- The UI is bound to loopback (`127.0.0.1`). Source PDFs, extracted text, database and derived passages stay local and are excluded from Git.

## Dependencies and OCR setup

- Runtime Python packages: Streamlit 1.68.0 and PyMuPDF 1.28.2. `requirements.lock.txt` records resolved transitive dependencies.
- OCR uses the local Tesseract CLI, not a cloud endpoint. The Python adapter needs the executable plus `eng` and `hin` language data for the specified scans. It checks the requested language before processing and provides a page-level error if missing.
- The Tesseract installation command was canceled during system installation. `tesseract` and its language files are not present in this environment. The two scan samples were not OCRed; no OCR text or OCR score is claimed. After a local Tesseract install, provide `VAIDH_TESSERACT_CMD` if it is not on `PATH`; set `TESSDATA_PREFIX` when needed. The installed language list is surfaced in the UI.
- PyMuPDF is offered under AGPL or commercial licensing. Review the official [PyMuPDF licensing terms](https://pymupdf.io/licensing) before distributing a proprietary build.

## Actual local observations

- Runtime used: Python 3.11.9, AMD64, Ryzen AI 5 330, 16 GB RAM; about 2.4 GB free RAM at earlier inspection. Disk had about 349 GB free.
- `scripts/ingest_task1_samples.py` processed 10 configured sample paths in 0.390 seconds. The four public selected-page paths included two native statute pages and two scan pages; all five matter PDFs extracted natively; one Hindi duplicate was skipped by exact SHA. Two scans were `ocr_unavailable`. Time is a single run including local storage, not a controlled benchmark. Peak RAM was not measured.
- `scripts/prepare_legal_passages.py` segmented 244 records / 1,000,000 words into 6,178 passages in 0.262 seconds on one run. This is a real local wall-clock observation, not a repeated benchmark.
- Entity check: two reference transcriptions (English and Hindi), four expected AMOUNT entities, exact document/type/text matching: 4 TP, 0 FP, 0 FN, precision 1.000, recall 1.000, F1 1.000. This is intentionally narrow and does not establish end-to-end OCR quality.
- The source manifest was rechecked after implementation: all 132 listed files matched size and SHA-256. Outputs were written to the ignored `vaidh/data/` directory.

## Tests

Run from `vaidh/`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

Coverage includes text and multipage PDFs, blank/malformed/encrypted/unsupported/oversized PDFs, scan detection, mocked OCR success and failure, missing Tesseract and Hindi language data, exact entity offsets, stable passage offsets/page maps, duplicate classes, immutable versions, retry without changing source bytes, matter isolation and source manifest integrity.

Earlier full validation: 25 tests ran in 1.882 seconds; 24 passed and one live OCR integration test was skipped because local Tesseract was unavailable. Superseded by the remediation rerun below. Streamlit returned HTTP 200 on 127.0.0.1:8508. The source manifest integrity test passed. The separate OCR diagnostic requested 2 scan pages and scored 0 because both returned ocr_unavailable; no OCR quality metric is claimed.

## Remaining limitations

1. Live English/Hindi OCR has not run because Tesseract installation was canceled. The OCR adapter and UI failure/retry paths are implemented, but Task 1 is not complete until real OCR and the supplied two-page CER check run with `eng` and `hin` data.
2. NER is intentionally rule-based and conservative. Person rules require name cues; Hindi names/dates and less common legal/organization forms can be missed. The one-page amount check is too small to claim broad quality.
3. Peak RAM and repeated timings were not measured. The one-run timings above should not be treated as performance claims.
4. PyMuPDF licensing needs review before proprietary distribution.

## Completion audit — 2026-12-20

Status: **PARTIALLY IMPLEMENTED**. The required two live OCR runs and an entity evaluation with a manually checked sample covering the assignment's required categories have not been completed. No quality threshold is stated by the assignment, so no acceptance threshold is inferred here.

### Exact evaluation requirement and current references

Task 1 page 2 permits either (a) OCR against the supplied synthetic-scan reference text or (b) a small checked expected-entity list. The metric guide on page 10 defines CER as Levenshtein character edits divided by reference characters, using the same stated normalization for prediction and reference. It defines entity matches by exact source span and label, with precision, recall and F1. The supplied `data/references/ocr_ground_truth.jsonl` contains two page-level text references (one English, one Hindi), not entity annotations. It requires preserving original text and amount/negation content.

The assignment-permitted checked entity subset now covers the English and Hindi supplied reference-text pages for AMOUNT only: 2 pages, 4 manually checked expected spans. It scored TP=4, FP=0, FN=0, P=1.000, R=1.000, F1=1.000 by exact document/type/text matching. This is limited to those four amount spans; it does not measure PERSON, ORGANIZATION, DATE or LEGAL_REFERENCE quality and is not an OCR score.

### OCR environment and run

Windows `winget list --id UB-Mannheim.TesseractOCR --exact` reported no installed package; `where.exe tesseract` found no executable; `VAIDH_TESSERACT_CMD` and `TESSDATA_PREFIX` are unset. The adapter's `available_languages()` raises `OcrUnavailableError: Tesseract OCR is not installed or not on PATH.` Therefore `eng` and `hin` availability cannot be queried. The app supports Tesseract language codes `eng` and `hin`, checks installed language data before recognition, accepts `VAIDH_TESSERACT_CMD`, and reports unavailable runtime/language per page without claiming extraction.

The OCR diagnostic requested one page from each supplied synthetic scan: 2 pages total, 0 successfully OCRed, 2 failed with `ocr_unavailable`; no text was extracted, processing-time-per-OCR-page and CER are unavailable. Both source samples are one-page scans. The exact checked expected text is present in the supplied JSONL. Once Tesseract plus both language files are installed, rerun `scripts/evaluate_task1_ocr.py`; it uses NFKC plus whitespace collapse for both sides and reports per-page CER. Mocked OCR tests do not count as live OCR evidence.

### Entity audit observations

The unit test exercises PERSON, ORGANIZATION, AMOUNT, DATE and LEGAL_REFERENCE on one synthetic string and checks text spans. That is functional regression coverage, not evaluation. There are no comprehensive entity annotations in the supplied data. A small manually checked entity subset is allowed by the assignment, but the current two-amount subset does not cover the full required schema. A read-only audit found paragraph markers included in organization spans such as `P1. Aster Components` and `B1. Malabar Trading`. The rule now excludes that marker shape; a regression test checks repeated organizations, exact offsets and full document/version/scope/page attribution. This fixes that observed boundary error but does not establish broad organization quality.

### Dependency licensing

Installed/pinned PDF package: PyMuPDF 1.28.2. It is offered under AGPLv3 or a commercial license. This is a student project, but its requested code ZIP is still a distribution artifact; review the AGPL obligations and included notices/source before sharing it, especially if the application is kept proprietary. No replacement is proposed: PyMuPDF currently provides the PDF page rendering required by the local OCR path as well as native text extraction.

### Latest regression evidence

Full suite after remediation: 27 tests ran in 1.921 seconds; 26 passed and one live OCR integration test was skipped because Tesseract is absent. The source manifest integrity test passed (132 listed files checked, 0 missing/mismatched). Existing tests cover native and multi-page extraction, mock OCR success/failure, entity spans, passage offsets, duplicate classes, version preservation, scope isolation and source integrity. The actual OCR and full-schema checked entity evaluation remain blockers.

### Mandatory Task 1 checklist

| Requirement | Status | Evidence or blocker |
|---|---|---|
| Process the specified English statute p31, Hindi statute p2, both scan p1 pages and all five one-page matter PDFs | Partial | Native pages and matter files processed; scan pages remain `ocr_unavailable`. |
| Show and visually compare extracted text; preserve amounts, dates and negation | Partial | UI shows source page beside extracted text; supplied scan OCR has not run. |
| Label names, dates, amounts and law references, with click-through source | Partial | Rules and source links exist; broad category quality is not established; observed organization-boundary false positives. |
| Public/client separation, recognize Hindi duplicate, preserve originals and old source links | Pass in code/tests | Exact duplicates, immutable versions and scope isolation tests pass; source manifest unchanged. |
| Prepare all 244 records / 1M words as traceable passages | Pass | Prior real run: 6,178 passages with record IDs/offsets/page map retained. |
| Evaluate OCR by supplied reference or entities by small checked list; report sample, score and limitation | Partial | Narrow English two-amount entity result exists; OCR CER unavailable and entity sample lacks category coverage. |


Remediation rerun: scripts/evaluate_task1_entities.py now reports 2 checked pages (English/Hindi), 4 expected and 4 predicted AMOUNT spans, TP=4, FP=0, FN=0, P/R/F1=1.000. This is still deliberately narrow. The added regressions cover repeated entities, page-2 attribution, Hindi amount spans and exclusion of P1.-style paragraph markers. No new source dataset files were written.

## OCR verification remediation ? 2026-12-22

Tesseract 5.4.0.20240606 was run via `VAIDH_TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe`; no system PATH change or installation was made. `TesseractOcr.available_languages()` reported `eng`, `hin`, and `osd`. Both supplied single-page scans completed with `ocr_extracted` on physical page 1 using catalog mappings `en` to `eng` and `hi` to `hin`.

The existing `scripts/evaluate_task1_ocr.py` compared the outputs with the supplied reference JSONL using NFKC plus whitespace collapse, and character-level Levenshtein distance divided by normalized reference character count. English: 318 reference characters, CER 0.0000 (0 edits). Hindi: 307 reference characters, CER 0.0130 (rounded; nonzero mismatch). Actual measured page processing times (full `extract_pdf` call, including PDF parsing and OCR): English 1.1663 s; Hindi 0.7525 s on one run. The evaluator itself does not time pages; these times came from separate per-page timed runs and are not benchmark averages. OCR output was not corrected.

Quality inspection: English retained invoice reference `OCR-2026-004`, INR 480,000 and INR 80,000, `NOT`, and the missing-recorded-date statement exactly under evaluator normalization. Hindi retained total 4,80,000 and received 80,000. It read the invoice identifier as `007\u0968-2026-004` instead of `OCR-2026-004`, a material mixed-script identifier error. Hindi negation `\u0928\u0939\u0940\u0902` was recognized. The nonzero Hindi CER confirms other character differences; extracted text must be checked against the page for legal or monetary use. Both page statuses and page numbers were `ocr_extracted` and `1`.

Full regression suite: 27 tests passed in 5.112 seconds, including live OCR, document store duplicate/version/isolation checks, entity exact offsets, corpus offsets, navigation and source integrity. The manifest integration check verified all 132 files with matching size and SHA-256. No source/reference files were modified.

Remaining limitations: this is two synthetic one-page samples and a single timed run per page; it does not establish accuracy for general legal scans, degraded pages, or broad Hindi OCR. Entity evaluation remains limited to four expected amount spans and does not establish quality for all required entity categories. Existing deterministic entity extraction limitations and PyMuPDF licensing review described above still apply. Task 1 must remain marked partial until every mandatory assignment criterion, including adequate checked entity evidence and demonstrated required ingestion/output review, is verified.
