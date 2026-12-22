# VAIDH Project Blueprint

## Discovery status

This plan follows the pack's README, DATA_FORMAT.md, required_inputs.json, dataset_statistics.json, file_manifest.json, document_manifest.json and meeting annotation materials, plus the architectural constraints supplied by the project owner. **The assignment PDF is present but its 13 pages could not be text-extracted or rendered by available local tools in this environment. Consequently, task/page labels below follow the five task structure indicated by the user, but the PDF page mapping and any PDF-only wording are pending direct review. No inferred page numbers are supplied.** See `DATA_AUDIT.md` for the audit boundary.

## Product vision and objectives

VAIDH is a local-first legal research and matter-preparation application. It must make source evidence, uncertainty, document version and provenance visible in every answer or extracted fact. It will share public legal records across matters while isolating all private client evidence and derived outputs. The supplied legal corpus is historical source text, not a certification of current law; all generated legal answers must be grounded in retrieved passages and must state when evidence is insufficient.

The initial product is one integrated Streamlit application with five clearly separated functional modules. It should run on CPU, avoid paid APIs, and train exactly two models: the required passage relevance reranker and contextual meeting semantic-role classifier. Rules or existing models may support OCR, extraction, claim checks and minutes assembly; no additional model training is planned.

## Verified requirements and module plan

The task names are mapped to the assignment's five workstreams as reflected in the supplied requirements, but page references need PDF review. Mandatory requirements and optional enhancements are separated in the traceability table below.

| Task | Requirements | Proposed module | Implementation approach | Test/evidence needed | Status |
|---|---|---|---|---|---|
| 1 | Mandatory: process exactly the specified four public PDF pages (English statute viewer p.31; Hindi statute p.2; controlled OCR English/Hindi scans p.1 each) and all five one-page client PDFs. Native extraction or OCR as appropriate; visually check output, preserve negations/numbers/dates; compare OCR with supplied synthetic references or checked entities and report sample size, score and limitation. Check deliberate Hindi duplicate identity without reprocessing. | Document ingestion and versioned matter files | Local page-limited extraction; OCR only for image scans; retain source bytes, page map, extractor/version, raw output and corrected text separately. Keep matter content scoped by owner. | Page selection checks; OCR CER/entity sample; extraction against visible pages; duplicate hashes; version/citation checks; one simulated extraction failure. | Requirements from pack verified; PDF page number pending. |
| 2 | Mandatory: sparse and dense retrieval each index all 244 records; Hybrid reuses both. Apply query court/date/document-type filters. Typed and fixed petition-derived question get 3–5 sentence source-grounded answers where evidence allows, with citations and abstention when unsupported. Evaluate Q01–Q10. Build a 10–15-record public graph with judgments and at least one statutory extract, used for three cases including Q09; show supported path and graph off/on answer. Run all nine claim checks; predict supported/unsupported/needs review using permitted evidence only, reject C07 without exposing other client text. Dynamic extraction/comparison of actual document values; preserve missing petition date and distinguish v1/v2. | Legal research and answer; public graph; claim checks and matter comparison submodule | BM25, compact fixed embeddings and hybrid rank fusion; cite-only answer assembly using an existing local inference capability or selected source sentences. Small explicit graph with passage-backed edges. Claims compare assertion to permitted cited evidence; never use reference_status as model input. Client comparisons parse selected source PDFs dynamically. | Full 244-record coverage; filtered result checks; query and citation evidence; graph path and off/on outputs; C01–C09 predictions/decisions and metrics; C07 denial; dynamic amounts/dates; v1 and v2 old/new citation test. | Pack-level requirements verified; exact PDF page mapping pending. |
| 3 | Mandatory: create at least 60 checked question-passage labels, at least 10 distinct questions from at least five train case families; each question needs positive and negative passages including hard negatives. Save question, IDs, exact passage, source offsets/ID, label and reason. Hold out whole case families before training: at least three validation questions from two families with positive and negative passages. Public questions/cases/references excluded from training including quoted copies. Train a lightweight scorer; select settings by held-out MRR@5. Do one one-variable ablation, select preferred on validation, retrain both configs on all training rows, freeze before public evaluation. Score Hybrid passages numerically. Public comparison uses same up-to-20 Hybrid candidates for both rerankers and first five of Hybrid baseline, with Recall@5 and MRR@5, per query and ten-query averages. Never insert known positives. Declare matching rules: document ID and dedup for document scoring; source/version and meaningful span overlap for passages; each reference once. | Passage retrieval and reranker | CPU-capable compact pairwise classifier or feature scorer with fixed pretrained embeddings plus trained lightweight head. Store checked examples and family split manifest. Freeze both configurations before public scoring. | Pair counts and provenance; family isolation assertion; validation MRR@5; ablation; deterministic candidate pools; per-query and mean Recall@5/MRR@5 tables; scored order; saved logs/predictions/checkpoints. | Requirements verified from pack; no example rows supplied yet. PDF page pending. |
| 4 | Mandatory: one compact contextual classifier fine-tuned on 80 train meetings, supplied span boundaries and full transcript context loaded via source_file. Tune only on 10 dev. Compare initial and fine-tuned predictions on same 10 public_eval meetings, same architecture/label mapping/spans/context rules. Exactly 12 roles from schema. Report macro-F1 and per-class precision/recall/F1/counts; explain initial predictor. Produce source-linked Client A minutes from predicted roles, preserving unknown assignees/deadlines and changed/cancelled actions/decisions. Client A meeting is private A evidence despite public_eval split. | Meeting role and minutes | Compact CPU-suitable pretrained contextual encoder fine-tuned with one 12-label head. Initial comparison is same architecture/head before fine-tuning. Deterministic minutes assembly from predicted roles with source span citations. | Split and source-span integrity checks; equal context and model config; macro-F1 and class metrics on public_eval; minute citation/unknown/revision checks; matter access denial. | Requirements verified from pack; class schema fixed. PDF page pending. |
| 5 | Mandatory per required_inputs: report before/after quality/time/RAM for one changed step; time one search configuration on ten public cases against full corpus; simulate one failure; perform Client A/B and corrected-copy checks; produce technical report, 3–4 minute demo and one scanned PDF of ten handwritten answers (two per task, each citing actual code and a source/row/log/prediction location). Submission deadline stated in pack: 25 Dec 2026, 11 AM IST. | Evaluation, audit and submission | Reproducible local evaluation commands and a Streamlit evidence view. Keep predictions, configs, logs and report outputs in project artifacts. | Timing/memory records, failure log/recovery, isolation/version checks, report/demo/answer checklist. | Pack-level requirements verified; exact PDF pages/wording pending. |

### Optional enhancements

The following are preferences or possible additions, not assignment requirements unless direct PDF review establishes otherwise: hybrid rank-fusion experiments beyond the one required reranker ablation; dense embedding fine-tuning; model-generated answers if a suitable CPU model is available; broader graph coverage; additional OCR/entity samples; extra explainability views. Do not implement optional work until mandatory paths fit CPU and time constraints. No extra trained model, full-corpus graph, separate summarizer training, audio transcription, calendar integration or paid API is proposed.

## Architecture

Use one integrated Streamlit process with five navigation sections/modules: **(1) ingestion and matter documents, (2) legal research/answers/graph, (3) passage reranker, (4) meeting roles/minutes, (5) evaluation and audit.** Keep module boundaries in Python packages and expose typed service functions so each module can be tested independently. No React/FastAPI is justified by the present local single-user assignment; revisit only if concurrent clients, remote deployment or a documented API consumer creates a demonstrated need.

Proposed boundaries:

- `ingestion`: selected-page native PDF text/OCR, provenance and extraction checks.
- `matter_store`: immutable versioned client documents and matter-scoped evidence.
- `corpus`: immutable legal records, chunking and offsets.
- `retrieval`: BM25, dense embedding index, hybrid fusion, metadata filters.
- `reranker`: trained scorer, checkpoint/config loading and numeric scoring.
- `graph`: source-backed public graph edges and path retrieval.
- `answering`: evidence selection, source-grounded response/abstention and citation validation.
- `claim_checks`: permission-aware support classifier/rules and evaluation.
- `meeting_roles`: contextual span model and prediction output.
- `minutes`: deterministic source-linked minutes assembled from predicted roles.
- `evaluation`: fixed query runners, metrics, timing/RAM and artifact writing.

Common interfaces should use `DocumentRef(id, version, owner_scope)`, `Passage(document_ref, start, end, text, metadata)`, `Query(text, filters, scope)`, and `RankedPassage(passage, score, method)`. Private services must receive explicit matter scope and reject unauthorized records before retrieval and cache lookup.

## Stack and CPU plan

- Python and Streamlit: one local application, low setup and assignment explicitly permits it.
- SQLite: local metadata, run registry, document-version pointers and job/audit state. Keep original PDFs and larger artifacts in checksummed files, not database blobs.
- BM25 implementation with a small dependency or standard Python; compact pretrained sentence embeddings for dense retrieval only after measuring CPU RAM/latency. Persist embeddings for all 244 records.
- PyTorch + a compact pretrained encoder only for the two required trained models. Choose a small CPU-capable encoder and sequence/context length after resource profiling. Use small batch sizes, gradient accumulation only if needed, deterministic seeds, early stopping on dev and saved checkpoints. If the machine cannot fine-tune within available time/RAM, report the blocker before substituting methods.
- Local OCR engine with English/Hindi support selected after availability/license/CPU evaluation; no installation or model download until implementation approval.
- Structured Python logging; redact text by default and log identifiers, hashes, scopes and run IDs.

No React, FastAPI, vector database, hosted API, paid service, orchestration system, or heavyweight graph/database infrastructure is needed for this scale and local CPU target.

## Training and evaluation boundaries

Legal records can all be searched, but reranker fitting must only see checked examples from training families. Hold out complete validation families with at least three questions across two families; the same held-out questions/passages are validation only. Public Q01–Q10, their case families and reference passages are evaluation only, including exact reference text quoted elsewhere. Train both ablation configurations on all training examples after choosing configuration by validation MRR@5, freeze both, then run public evaluation. Candidate pool and filters are fixed and shared between configurations.

Meeting classifier training uses the 80 meeting train split; tune only on the 10 dev meetings; public evaluation is the 10 public_eval meetings. Use supplied span boundaries and full transcript context; do not pass labels, split or provenance fields to the model. Keep role order fixed to label_schema.json: OTHER, FACT, LEGAL_REFERENCE, LEGAL_INTERPRETATION, DOCUMENT_STATUS, ACTION_ITEM, DECISION, RECOMMENDATION, OPEN_QUESTION, RISK, SCHEDULED_EVENT, DEADLINE. Report macro-F1 over all 12 labels, with zero for undefined F1, plus per-class precision/recall/F1 and counts.

Claim/OCR/search references are evaluation-only. Predictions must be made before opening reference statuses/text for scoring. For answers, retrieval candidates may include public records but must obey query filters; legal citations identify stored source passages and do not imply current-law validation.

## Privacy, versions and citations

The public legal corpus is shared by both clients. Client A and B private PDFs, meeting information, generated minutes, answers, embeddings and caches are matter-specific. Client A's meeting is private A evidence even though its model split is public_eval. Include matter ID in all storage predicates, UI selections, service calls and cache keys. Reject cross-matter requests, including C07. Avoid private text in logs. Never combine A and B private evidence in one retrieval or prompt.

Keep `response_v1` and `response_v2` as separate immutable versions; v2 is the corrected/current copy for new comparisons. Existing citations continue to resolve to the originally cited version. Preserve the petition's absent receipt date as unknown; dates stated in responses are party/document assertions rather than confirmed payment evidence.

## Reproducibility

Record source pack version and hashes, code revision, dependencies, model/tokenizer revision, CPU/RAM details, seeds, chunk offsets, query IDs, filters, split and family IDs, training configuration, checkpoints and per-example predictions. Save evaluation tables and logs in machine-readable form. Freeze model hashes before public evaluation. Capture latency and peak RAM for one before/after change and full-corpus search timing. Do not report metrics before running the corresponding evaluations.

## Milestones

1. Resolve exact PDF task wording/page mapping; record hardware, Python and available OCR/model resources.
2. Establish immutable data contracts, split/offset/hash checks, version pointers and tenant isolation.
3. Build ingestion and document version review for required pages/files.
4. Implement full-coverage BM25/dense/hybrid retrieval, filters, cited answer path and small public graph.
5. Create checked ranker examples and family holdout; train/ablate/freeze/evaluate reranker.
6. Fine-tune and evaluate contextual meeting classifier; generate source-linked Client A minutes.
7. Add claim checks, dynamic comparison, OCR evaluation and integrated Streamlit interface.
8. Run isolation/failure/version checks, collect required measures and prepare report/demo/submission artifacts.

## Risks

- CPU time/RAM may constrain contextual fine-tuning and dense embeddings: profile first and choose a compact encoder; document limits.
- Small checked ranker data and recurring synthetic meeting templates limit generalization: hold out families, include hard negatives and report uncertainty.
- Public positive references are not exhaustive: use anchor-based wording and never add positives to candidate pools.
- OCR can corrupt amounts, negation and dates: preserve raw extraction and verify against page images.
- Private leakage through derived outputs or caches: scope every operation, deny by default and test cross-client cases.
- Version drift can invalidate citations: immutable version IDs and source links.
- Legal corpus may be stale or incomplete: show source date and abstain when corpus evidence is inadequate.
