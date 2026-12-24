"""Immutable, source-addressable records produced by document ingestion."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PageExtraction:
    document_id: str
    version_id: str
    scope: str
    page_number: int
    text: str
    method: str
    status: str
    error: str | None = None
    has_images: bool = False

    @property
    def source_ref(self) -> str:
        return f"vaidh://{self.scope}/{self.document_id}/{self.version_id}/page/{self.page_number}"


@dataclass(frozen=True, slots=True)
class ExtractedEntity:
    document_id: str
    version_id: str
    scope: str
    page_number: int
    text: str
    entity_type: str
    start: int
    end: int
    confidence: float | None = None

    @property
    def source_ref(self) -> str:
        return f"vaidh://{self.scope}/{self.document_id}/{self.version_id}/page/{self.page_number}#char={self.start}:{self.end}"


@dataclass(frozen=True, slots=True)
class PassageRecord:
    passage_id: str
    document_id: str
    version_id: str
    scope: str
    page_number: int | None
    page_range: tuple[int, int] | None
    text: str
    start: int
    end: int
    offset_unit: str = "Unicode code points; page-local for PDF pages, document-local for corpus records"

    @property
    def source_ref(self) -> str:
        page = self.page_number if self.page_number is not None else f"{self.page_range[0]}-{self.page_range[1]}" if self.page_range else "text"
        return f"vaidh://{self.scope}/{self.document_id}/{self.version_id}/page/{page}#char={self.start}:{self.end}"


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    document_id: str
    version_id: str
    file_name: str
    scope: str
    file_sha256: str
    content_fingerprint: str | None
    status: str
    pages: tuple[PageExtraction, ...]
    error: str | None = None
    language: str = "eng"

