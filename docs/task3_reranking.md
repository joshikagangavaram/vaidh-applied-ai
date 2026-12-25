# Task 3 — Legal Search Reranking

## Overview

Task 3 adds a lightweight, CPU-only learning-to-rank stage after Task 2 Hybrid retrieval.

The reranker scores question-passage pairs using lexical relevance features and NumPy logistic regression.

## Implementation

Core components:

- `core/reranking/features.py` — extracts question-passage relevance features.
- `core/reranking/model.py` — NumPy logistic regression with feature standardisation and L2 regularisation.
- `scripts/prepare_task3_candidates.py` — original candidate preparation utility.
- `scripts/train_task3_reranker.py` — original training and model-selection utility.
- `scripts/train_task3_final.py` — original final training utility.
- `scripts/evaluate_task3_reranker.py` — original public evaluation utility.
- `scripts/create_task3_reannotation_draft.py` — creates the reconstructed annotation draft.
- `scripts/train_task3_reconstructed.py` — trains isolated reconstructed experiments.
- `scripts/evaluate_task3_reconstructed.py` — evaluates the reconstructed checkpoints independently.

The feature extractor uses six features:

1. Query-term coverage.
2. Passage-term precision.
3. Query bigram coverage.
4. Exact normalized phrase match.
5. Log-transformed query length.
6. Log-transformed passage length.

The model uses NumPy logistic regression with a learning rate of 0.05, 1,200 epochs and L2 regularisation of 0.01.

Two configurations are compared:

- `full_features` — all six features.
- `without_bigram_overlap` — excludes bigram coverage.

## Annotation provenance

The original 83 reviewed annotations (68 training and 15 validation pairs) were accidentally overwritten during candidate preparation and could not be recovered.

A separate reconstructed annotation experiment was therefore created. These annotations must not be represented as the original reviewed labels.

The reconstructed draft contains:

| Split | Labelled pairs | Positive | Negative |
|---|---:|---:|---:|
| Training | 324 | 137 | 187 |
| Validation | 15 | 11 | 4 |

The validation candidate pool also contains 10 unlabelled candidates. These are not used to calculate labelled validation MRR.

The reconstructed training data covers 10 training questions and 5 training case families. Validation covers 3 separate questions and 2 case families. Training and validation case families are kept separate.

The reconstruction manifest records the source and backup hashes, output hash, annotation counts and provenance limitations.

## Reconstructed training and model selection

Both configurations were trained using the reconstructed training annotations.

### Validation results

| Configuration | Validation MRR@5 |
|---|---:|
| Full features | 1.0000 |
| Without bigram overlap | 1.0000 |

Both configurations tied on validation. The deterministic tie-break selected `full_features`.

Validation labels were used for model selection, not for fitting model weights. Public evaluation results were not used to fit weights or select the configuration.

The isolated experiment and checkpoints are stored in:

`artifacts/task3_reconstructed_experiment/`

The experiment includes:

- `model_selection.json`
- `training_manifest.json`
- `task3_reranker_full_features.npz`
- `task3_reranker_without_bigram_overlap.npz`
- `task3_reconstructed_public_evaluation.json`

Checkpoint SHA-256 hashes are recorded in the training manifest.

## Public evaluation

The reconstructed evaluator uses the ten supplied Task 2 evaluation queries, including the petition-derived Q10 question.

For each query:

- Hybrid retrieval generates the candidate pool.
- Both rerankers receive the same candidates.
- Supplied retrieval filters and reference information are preserved.
- Reference passages are not artificially inserted into the candidate pool.
- Results are deduplicated by document ID before top-5 metrics are calculated.
- Both configurations are evaluated against the same supplied positive references.

The supplied reference IDs are not necessarily exhaustive relevance judgments. Metrics should therefore be interpreted in that context.

### Aggregate results

| Configuration | Mean MRR@5 | Mean Recall@5 |
|---|---:|---:|
| Task 2 Hybrid baseline | 0.8167 | 0.9500 |
| Full-feature reranker | **0.8833** | **1.0000** |
| Without-bigram ablation | 0.8333 | 1.0000 |

The selected full-feature reranker improves mean MRR@5 from 0.8167 to 0.8833 and mean Recall@5 from 0.9500 to 1.0000.

The full-feature configuration also outperforms the without-bigram configuration on public mean MRR@5. This supports retaining bigram coverage in this experiment.

### Per-query MRR@5

| Query | Hybrid | Full features | Without bigram |
|---|---:|---:|---:|
| Q01 | 0.3333 | 0.5000 | 0.5000 |
| Q02 | 0.3333 | 1.0000 | 1.0000 |
| Q03 | 1.0000 | 1.0000 | 1.0000 |
| Q04 | 1.0000 | 1.0000 | 1.0000 |
| Q05 | 1.0000 | 0.3333 | 0.3333 |
| Q06 | 1.0000 | 1.0000 | 1.0000 |
| Q07 | 0.5000 | 1.0000 | 1.0000 |
| Q08 | 1.0000 | 1.0000 | 1.0000 |
| Q09 | 1.0000 | 1.0000 | 1.0000 |
| Q10 | 1.0000 | 1.0000 | 0.5000 |

Q02 and Q07 improve over the Hybrid baseline. Q05 is a regression for both rerankers and should be considered during future evaluation.

## Reproduction

Run commands from the repository root with the project virtual environment activated.

The reconstructed experiment is reproduced using:

```powershell
python .\scripts\train_task3_reconstructed.py
python .\scripts\evaluate_task3_reconstructed.py
```

## Limitations

- The reranker uses lexical features rather than a semantic language model.
- Reconstructed annotations are not equivalent to the original reviewed annotations.
- Validation contains only three questions, so a perfect validation MRR does not establish broad generalisation.
- Public evaluation covers ten queries and uses supplied positive references.
- Q05 demonstrates that reranking can sometimes lower the first relevant result's position.

## Final status

Reconstructed Task 3 training, validation, public evaluation and artifact verification are complete.

The selected configuration is `full_features`.

All reported metrics belong to the reconstructed experiment and must be presented with the annotation provenance caveat.
