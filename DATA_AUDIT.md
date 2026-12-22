# VAIDH Data Audit

## Scope and limitations

Inspected the extracted student pack's README.md, DATA_FORMAT.md, required_inputs.json, dataset_statistics.json, file_manifest.json, document_manifest.json, meeting guide and label schema, plus representative rows of each relevant JSONL. Archive extraction preserved the top-level `Applied_AI_Student_Pack/` tree under `student_pack/`.

The assignment PDF is present at `student_pack/Applied_AI_Student_Pack/Applied_AI_Assignment.pdf` (1,235,250 bytes). I attempted available local text-reading paths, but there is no installed PDF extraction/OCR utility and Word automation did not return content. Thus **I cannot verify that all 13 pages were inspected**, cannot provide reliable PDF page numbers, and cannot certify PDF-only wording. This audit does not claim otherwise. The exact machine-readable requirements in `required_inputs.json` and supporting pack files are documented below; the traceability table in PROJECT_BLUEPRINT.md marks page mapping pending rather than guessing.

## Integrity

The extracted pack contains 133 files and 16,403,309 bytes. `file_manifest.json` lists 132 files with itself excluded. Every listed file matched its recorded byte size and SHA-256 (132 checked, 0 missing or mismatched). No supplied dataset file was changed. No model predictions or evaluation scores were produced.

## Dataset inventory

| Source | Actual/manifest count | Notes |
|---|---:|---|
| `data/clean_corpus/documents.jsonl` | 244 records; 1,000,000 words | 241 judgments and 3 statutory extracts; source text and IDs to remain unchanged |
| `data/clean_corpus/splits.jsonl` | 244 mappings | train 201, dev 30, public_eval 10, shared_public_reference 3 |
| `data/evaluation/retrieval_queries.jsonl` | 10 | Q01–Q09 written questions; Q10 fixed question derived from Client A petition |
| `data/evaluation/retrieval_reference_passages.jsonl` | 10 query records | known positive anchors only; not exhaustive; scoring only |
| Public raw PDFs | 7 files | 4 sample pages required: English statute viewer page 31, Hindi page 2, synthetic English scan page 1 and synthetic Hindi scan page 1 |
| Matter PDFs | 5 | A petition, A response_v1, A response_v2; B private_note and response |
| Meeting transcripts | 100 | 59,570 total words per statistics; Client A transcript is 666 words |
| Meeting train/dev/public_eval JSONL | 80/10/10 meetings | 4,546 spans total: 3,893/316/337; one of exactly 12 labels per span |
| OCR ground truth | 2 records | controlled synthetic English/Hindi page references, not original-statute ground truth |
| Claim checks | 9 | C01–C09, evaluation only |
| Checked relevance examples | 0 supplied | Student creates at least 60 within train-family constraints |

## Schemas and examples inspected

`documents.jsonl` includes document and case family IDs, document type/title/court/date, citations/bench/language, exact text, word count, text SHA-256, representation, page-map availability/map, metadata status and provenance. One inspected row was a judgment with an 872-word text and `original_page_map_available=false`; judgment source links should use document offsets. Statutory extracts have source page maps.

`splits.jsonl` maps document ID, family ID and split. Search must index every record, but ranker training and validation obey family-level restrictions.

Retrieval queries provide ID, input type, question, public corpus scope and filters such as court/date cutoff. Reference rows contain document ID, text hash, exact source passage and Unicode codepoint offsets. The reference set is described as known positives, not exhaustive.

Meeting rows contain meeting ID, source_file, split, source hash/date and spans. Each span has speaker/turn, exact text, codepoint offsets, span ID and label, with provenance fields retained for audit only. Load full transcript context through source_file relative to pack root; transcripts are not embedded in JSONL. The label schema fixes 12 names: OTHER, FACT, LEGAL_REFERENCE, LEGAL_INTERPRETATION, DOCUMENT_STATUS, ACTION_ITEM, DECISION, RECOMMENDATION, OPEN_QUESTION, RISK, SCHEDULED_EVENT, DEADLINE.

Manifest files record source hashes, ownership, synthetic/public status and provenance. Null/unknown metadata must remain unknown, not filled by inference.

## Required input and evaluation boundaries

PDF processing policy specifies only English Contract Act page 31, Hindi page 2, page 1 of each synthetic scan, and all five one-page client PDFs. Physical viewer page count starts at 1; English p.31 means one page only. Use native extraction or OCR according to page content; visually check. Compare OCR against supplied scan references or a small checked entity sample, reporting sample size, score and an error/limitation. Compare the deliberate Hindi duplicate for content identity rather than reprocessing all pages. Full-statute OCR is unnecessary; originals remain available for source inspection.

For retrieval, Sparse and Dense index all 244 records; Hybrid reuses both. Run the same ten cases and filters for Sparse/Dense/Hybrid. Task 3's public evaluation uses up to 20 Hybrid candidates per query (all if fewer), the same pool for both frozen rerankers, and the first five results from baseline/reranked orders. Calculate Recall@5 and MRR@5, per query and ten-question means. Never inject known positives. For document scoring, match document ID and deduplicate before top five. For passage scoring, require same source/version and a declared meaningful source-span overlap rule; count each reference once.

Reranker training examples must use at least 10 distinct questions from at least five train case families, with 60 or more checked question-passage-label rows and relevant/irrelevant passages for each question. Hold out whole families before training: at least three validation questions from two families, each with both relevance labels. These can be included in the 60 total, but validation families/passages are excluded from training. Public questions, cases and references—including reference text quoted in other cases—are excluded from fitting. No legal dev labels are supplied; optional dev annotation must not update model weights. Choose settings by held-out MRR@5, run one controlled ablation, retrain both configurations on all training rows, freeze both before public evaluation.

Meeting training starts with train.jsonl; use dev.jsonl for tuning and public_eval.jsonl for one held-out evaluation. Use supplied boundaries and transcript context; no segmentation model needed. Initial and fine-tuned classifier use the same architecture, role mapping, spans and context. Compare on the same public_eval meetings using macro-F1 and per-class precision/recall/F1/counts, with all 12 labels and zero for undefined F1. Client A meeting belongs to public_eval but remains private Client A evidence.

Claim check references contain reference_status for scoring only, not checker input. Run all nine checks with matter permissions; C07 must be rejected without disclosing the other client's content. Dynamic client comparisons must extract values from currently selected source PDFs, not populate answers from reference files. Preserve missing petition receipt date, compare payment status/amount/actual payment date (not invoice/due dates), select response_v2 as current, and keep old v1 citations attached to v1.

## Missing, inconsistent and synthetic fields

- No student-created relevance pairs or legal dev relevance labels are supplied.
- Corpus metadata may be null and is marked as supplied, not independently verified.
- The Client A petition's receipt date is absent. The two reply versions state different dates; these remain separate document assertions, not proof of a transfer.
- Meeting action owners and deadlines can be unstated; preserve missing values. The meeting labels are provisional, and recurring synthetic templates limit generalization.
- OCR scans, client documents and meetings are synthetic. Statute/judgment corpus is source text, not certification of current law.
- The meeting guide states spans align with transcript substrings and cover spoken non-whitespace text; I inspected examples but did not independently reconstruct all 4,546 spans in this audit.
- The two Hindi statute files are deliberate duplicates. The file manifest validates each file against its own hash; content-to-content equality was not independently computed in this session.

## Client separation

Client A: `data/matters/matter-a/petition.pdf`, `response_v1.pdf`, `response_v2.pdf`, plus `data/meetings/client_a_meeting.txt`. Client B: `data/matters/matter-b/private_note.pdf` and `response.pdf`. Shared public law is available to both. Private documents, meeting transcripts, generated minutes, answers, embeddings and cached outputs are not. The evaluation split name grants no other client permission. C07 provides a required denial check. Keep v1 and v2 immutable and preserve source links to the version originally cited.

## Exact PDF review status

The PDF presence and file integrity are verified, but its 13 pages and page-specific assignment instructions remain unreviewed because local extraction/rendering failed. Therefore, this audit does not claim exact PDF task verification. A PDF-capable reader or page text is needed before final task-to-page traceability can be marked complete.
