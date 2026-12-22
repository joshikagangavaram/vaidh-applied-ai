"""Process the configured PDF sample pages and five matter files locally."""
from __future__ import annotations

import time
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.settings import Settings
from core.document_processing.catalog import SampleCatalog
from core.document_processing.service import DocumentService
from core.document_processing.store import DocumentStore


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    pack_root = project_root.parent / "student_pack" / "Applied_AI_Student_Pack"
    catalog = SampleCatalog(pack_root)
    if not catalog.samples:
        raise SystemExit("Configured source samples are unavailable.")
    settings = Settings.from_env()
    store = DocumentStore(settings.data_dir, settings.database_path)
    service = DocumentService(store, max_bytes=settings.max_upload_bytes)
    started = time.perf_counter()
    for sample in catalog.samples:
        data = sample.path.read_bytes()
        parent = sample.parent_version_id
        if parent and not any(row["version_id"] == parent for row in store.list_versions(sample.scope, sample.document_id)):
            parent_sample = next((item for item in catalog.samples if item.scope == sample.scope and item.document_id == sample.document_id and item.version_id == parent), None)
            if parent_sample:
                service.ingest(parent_sample.path.name, parent_sample.path.read_bytes(), parent_sample.scope, parent_sample.language, parent_sample.pages, parent_sample.document_id, parent_sample.version_id)
        outcome = service.ingest(sample.name, data, sample.scope, sample.language, sample.pages, sample.document_id, sample.version_id, parent)
        page_states = ",".join(page.status for page in outcome.extraction.pages) or "duplicate-skipped"
        print(f"scope={sample.scope} document={outcome.extraction.document_id} version={outcome.extraction.version_id} status={outcome.extraction.status} pages={page_states}")
    print(f"sample_count={len(catalog.samples)} elapsed_seconds={time.perf_counter() - started:.3f}")


if __name__ == "__main__":
    main()
