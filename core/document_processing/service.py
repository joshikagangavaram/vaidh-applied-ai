"""Orchestrates local extraction, entity tagging, passage creation and storage."""
from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Sequence

from .entities import extract_entities
from .models import ExtractionResult
from .ocr import OcrProvider
from .passages import segment_pages
from .processor import extract_pdf
from .store import DocumentStore, RegistrationResult


@dataclass(frozen=True, slots=True)
class IngestionOutcome:
    extraction: ExtractionResult
    registration: RegistrationResult | None
    entity_count: int = 0
    passage_count: int = 0


class DocumentService:
    def __init__(self, store: DocumentStore, ocr_provider: OcrProvider | None = None, max_bytes: int = 30 * 1024 * 1024):
        self.store = store
        self.ocr_provider = ocr_provider
        self.max_bytes = max_bytes

    def ingest(self, file_name: str, data: bytes, scope: str, language: str = "eng", page_numbers: Sequence[int] | None = None, document_id: str | None = None, version_id: str | None = None, parent_version_id: str | None = None, force_ocr_pages: set[int] | None = None) -> IngestionOutcome:
        document_id = document_id or str(uuid.uuid4())
        version_id = version_id or str(uuid.uuid4())
        digest = hashlib.sha256(data).hexdigest()
        # Exact duplicates are resolved before parsing, so a deliberate alias never triggers a second OCR pass.
        exact = self.store.find_exact(scope, digest)
        if exact:
            skipped = ExtractionResult(exact["document_id"], exact["version_id"], file_name, scope, digest, None, "duplicate_skipped", ())
            registration = self.store.register(skipped, data)
            return IngestionOutcome(skipped, registration)
        result = extract_pdf(data, file_name, scope, document_id, version_id, language, page_numbers, force_ocr_pages, self.ocr_provider, self.max_bytes)
        if result.status in {"unsupported", "too_large", "malformed", "encrypted", "empty", "invalid_page_selection"}:
            return IngestionOutcome(result, None)
        registration = self.store.register(result, data, parent_version_id)
        if not registration.created:
            duplicate_result = ExtractionResult(registration.document_id, registration.version_id, file_name, scope, digest, result.content_fingerprint, "duplicate_skipped", ())
            return IngestionOutcome(duplicate_result, registration)
        entities = tuple(entity for page in result.pages if page.text for entity in extract_entities(page.text, result.document_id, result.version_id, scope, page.page_number))
        passages = segment_pages(result.pages)
        self.store.persist_derivatives(scope, registration.document_id, registration.version_id, entities, passages)
        return IngestionOutcome(result, registration, len(entities), len(passages))

    def reprocess_page_with_ocr(self, document_id: str, version_id: str, scope: str, page_number: int, language: str) -> IngestionOutcome:
        data = self.store.get_pdf_bytes(scope, document_id, version_id)
        versions = self.store.list_versions(scope, document_id)
        version = next((row for row in versions if row["version_id"] == version_id), None)
        if version is None:
            raise FileNotFoundError("Document version is not available in this scope.")
        result = extract_pdf(data, version["file_name"], scope, document_id, version_id, version["language"], [page_number], {page_number}, self.ocr_provider, self.max_bytes)
        page = result.pages[0] if result.pages else None
        if page is None or page.status != "ocr_extracted":
            return IngestionOutcome(result, RegistrationResult(document_id, version_id, self.store.version_path(scope, document_id, version_id), created=False))
        entities = extract_entities(page.text, document_id, version_id, scope, page_number)
        passages = segment_pages([page])
        self.store.replace_page_derivatives(page, entities, passages)
        return IngestionOutcome(result, RegistrationResult(document_id, version_id, self.store.version_path(scope, document_id, version_id), created=False), len(entities), len(passages))

