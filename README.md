# VAIDH – Applied AI Legal Intelligence

VAIDH is a local, CPU-compatible legal document intelligence application integrating document processing, legal research, evidence analysis, and meeting intelligence.

## 1. Features

- **Document Intelligence:** PDF validation, text extraction, OCR for scanned PDFs, source references, entity extraction, document versioning and duplicate tracking.
- **Legal Research:** Sparse/BM25, dense hashed-vector, hybrid retrieval, source-backed knowledge graph and Task 3 reranking.
- **Evidence Analysis:** Document comparison, claim checking, conflicting assertion identification, corrected document versions and source traceability.
- **Meeting Intelligence:** Twelve-role semantic classification, transcript analysis and structured meeting-minute generation.
- **Privacy:** Separate public, Client A and Client B document scopes with access isolation.

## 2. Requirements

- Python 3.11 recommended.
- Windows, macOS or Linux.
- Local browser.
- Tesseract OCR for scanned PDFs (English and Hindi language data supported).

## 3. Installation

### Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### macOS/Linux

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Windows OCR configuration

For a standard Tesseract installation:

```powershell
$env:VAIDH_TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
$env:TESSDATA_PREFIX = "C:\Program Files\Tesseract-OCR\tessdata"
& $env:VAIDH_TESSERACT_CMD --list-langs
```

OCR is optional for native-text PDFs but required for scanned PDFs.

## 4. Launch application

```powershell
streamlit run app.py --server.address 127.0.0.1
```

Open the local URL displayed by Streamlit.

## 5. Testing

Run the test suite:

```powershell
python -m unittest discover -s tests -p "test_*.py" -v
```

Run the retrieval evaluation:

```powershell
python scripts/evaluate_task2_search.py
```

## 6. Reproducing task evaluations

### Task 1 – Document Processing and OCR

```powershell
python scripts/evaluate_task1_ocr.py
```

This evaluates OCR extraction and text preservation using the configured OCR engine and available language data.

### Task 2 – Legal Retrieval

```powershell
python scripts/evaluate_task2_search.py
```

This evaluates Sparse, Dense and Hybrid retrieval over the public legal corpus.

### Task 3 – Reranker

Training and evaluation scripts:

```powershell
python scripts/train_task3_reconstructed.py
python scripts/train_task3_reranker.py
python scripts/evaluate_task3_reranker.py
```

See the Task 3 experiment artifacts and training manifests for the recorded configuration and evaluation results.

**Data provenance:** The supplied student pack did not contain the expected checked relevance examples. The reconstructed experiment uses reconstructed training labels. These must not be represented as supplied or independently verified annotations. Public evaluation data is kept separate from model fitting.

### Task 4 – Meeting Intelligence

Meeting Intelligence uses a twelve-role classification schema and generates structured meeting minutes.

See:

- `artifacts/task4_meeting_intelligence/`
- `evaluation_report.json`
- `client_a_minutes.json`

The baseline model was selected using development macro-F1. Contextual model results and selection details are recorded in the evaluation report. Explicit rules can override model predictions. Missing owners or deadlines are not invented.

### Task 5 – Reliability and Performance

See:

- `artifacts/task5_report.md`
- `artifacts/task5_before_optimization.json`
- `artifacts/task5_after_optimization.json`

The benchmark compares retrieval performance before and after term-frequency caching. Runtime, traced memory and retrieval quality are recorded in the artifacts.

## 7. Storage and privacy

Settings use `VAIDH_*` environment variables. `.env.example` documents configuration options; `.env` is not loaded automatically.

Uploaded documents and derived records are stored locally under the ignored `data/` directory. Client scopes include `public`, `matter-a` and `matter-b`.

Document versions preserve original source references. Workspace-level access checks prevent cross-client document access.

No remote credentials or external services are required for the local application.

## 8. Known limitations

- Dense retrieval uses hashed-vector representations rather than a pretrained semantic embedding model.
- Knowledge graph retrieval only returns supported relationships; some queries may have no supported graph path.
- Task 3 training labels were reconstructed because the supplied pack lacked the expected checked relevance dataset.
- Contextual meeting classification did not outperform the selected baseline on development macro-F1.
- Client B evidence-comparison cases are not configured in the supplied demonstration dataset.
- OCR accuracy depends on scan quality and installed language data.
- The application provides evidence analysis, not legal advice or judicial findings.

## 9. Dependency licensing

PyMuPDF is distributed under AGPL or a commercial license. Review its licensing requirements before proprietary distribution or deployment.