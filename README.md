# VAIDH

VAIDH is a local legal document intelligence workspace. Document Intelligence supports PDF text extraction, page-level source links, conservative rule-based entity tags, duplicate/version tracking and source-linked passage segmentation. Legal Research now includes local Sparse/BM25, Dense hashed-vector and Hybrid retrieval over all 244 public corpus records, plus a small source-backed public citation graph. The dense baseline is lexical rather than pretrained semantic retrieval; details and measured limits are in `docs/task2_legal_search.md`. Task 3 reranking, evidence decisions and meeting predictions remain unavailable.

## Requirements

- Python 3.11 recommended
- Local browser
- Tesseract OCR is optional for native-text PDFs and required for scanned pages; install only the language data needed (`eng` or `hin`). OCR runs locally.

## Create and activate a virtual environment

PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

macOS/Linux:

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

For Tesseract, set `VAIDH_TESSERACT_CMD` if the executable is not on `PATH`. Set `TESSDATA_PREFIX` when language files are stored outside the engine's default data directory. The UI reports missing engine/language data and leaves affected pages in an explicit error state.

## Run and test

```powershell
streamlit run app.py --server.address 127.0.0.1
python -m unittest discover -s tests -p "test_*.py" -v
python scripts/evaluate_task2_search.py
```

## Local storage and privacy

Settings use `VAIDH_*` environment variables; `.env.example` documents non-secret options and `.env` is not loaded automatically. No credentials or remote services are required. Uploaded source PDFs and derived records are stored under the ignored local `data/` directory, separated by `public`, `matter-a` and `matter-b`. Logs contain operational status only, never document, claim or transcript text. Files are not uploaded.

## Dependency licensing

PyMuPDF is distributed under AGPL or a commercial license. Review the license terms before distributing or deploying a proprietary version. The current local foundation uses the package for PDF parsing and page rendering.

### Windows OCR setup

Install Tesseract OCR with the eng and hin language data. For the standard installation path, run these commands in PowerShell before launching VAIDH:

```powershell
$env:VAIDH_TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
$env:TESSDATA_PREFIX = "C:\Program Files\Tesseract-OCR\tessdata"
& $env:VAIDH_TESSERACT_CMD --list-langs
```
