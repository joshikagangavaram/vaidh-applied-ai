"""Page-preserving PDF validation, extraction and conditional OCR."""
from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Sequence

import pymupdf

from .models import ExtractionResult, PageExtraction
from .ocr import OcrProvider, OcrUnavailableError, ocr_language

MAX_DEFAULT_BYTES = 30 * 1024 * 1024


def content_fingerprint(pages: Sequence[PageExtraction]) -> str | None:
    if not pages or not any(page.text.strip() for page in pages):
        return None
    if any(page.status in {"ocr_unavailable", "page_error", "ocr_empty"} for page in pages):
        return None
    normalized = " ".join(" ".join(unicodedata.normalize("NFKC", page.text).split()) for page in pages)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def extract_pdf(data: bytes, file_name: str, scope: str, document_id: str, version_id: str, language: str = "eng", page_numbers: Sequence[int] | None = None, force_ocr_pages: set[int] | None = None, ocr_provider: OcrProvider | None = None, max_bytes: int = MAX_DEFAULT_BYTES) -> ExtractionResult:
    file_hash = hashlib.sha256(data).hexdigest()
    if not file_name.lower().endswith(".pdf") or not data.startswith(b"%PDF-"):
        return ExtractionResult(document_id, version_id, file_name, scope, file_hash, None, "unsupported", (), "Only valid PDF files are supported.")
    if len(data) > max_bytes:
        return ExtractionResult(document_id, version_id, file_name, scope, file_hash, None, "too_large", (), f"File exceeds the {max_bytes} byte upload limit.")
    try:
        pdf = pymupdf.open(stream=data, filetype="pdf")
    except (pymupdf.FileDataError, ValueError, RuntimeError):
        return ExtractionResult(document_id, version_id, file_name, scope, file_hash, None, "malformed", (), "The PDF could not be opened.")
    with pdf:
        if pdf.needs_pass:
            return ExtractionResult(document_id, version_id, file_name, scope, file_hash, None, "encrypted", (), "The PDF is encrypted and no password was provided.")
        if pdf.page_count == 0:
            return ExtractionResult(document_id, version_id, file_name, scope, file_hash, None, "empty", (), "The PDF contains no pages.")
        requested = list(page_numbers) if page_numbers is not None else list(range(1, pdf.page_count + 1))
        invalid = [number for number in requested if number < 1 or number > pdf.page_count]
        if invalid:
            return ExtractionResult(document_id, version_id, file_name, scope, file_hash, None, "invalid_page_selection", (), f"Requested page(s) outside 1–{pdf.page_count}: {invalid}.")
        pages: list[PageExtraction] = []
        forced = force_ocr_pages or set()
        for number in requested:
            page = pdf[number - 1]
            has_images = False
            try:
                native = page.get_text("text", sort=True)
                has_images = bool(page.get_images(full=True))
                has_drawings = bool(page.get_drawings())
                visual_without_text = not native.strip() and (has_images or has_drawings)
                corrupt_text = native.count("\ufffd") / max(1, len(native)) > 0.01
                if number in forced or visual_without_text or corrupt_text:
                    if ocr_provider is None:
                        raise OcrUnavailableError("OCR was required for this page, but no OCR provider is configured.")
                    text = ocr_provider.recognize(page, ocr_language(language))
                    status = "ocr_extracted" if text.strip() else "ocr_empty"
                    method = "ocr"
                elif native.strip():
                    text, method, status = native, "native", "extracted"
                else:
                    text, method, status = "", "none", "empty"
                pages.append(PageExtraction(document_id, version_id, scope, number, text, method, status, has_images=has_images))
            except OcrUnavailableError as exc:
                pages.append(PageExtraction(document_id, version_id, scope, number, "", "ocr", "ocr_unavailable", str(exc), has_images))
            except Exception as exc:
                pages.append(PageExtraction(document_id, version_id, scope, number, "", "error", "page_error", f"{type(exc).__name__}: page processing failed.", has_images))
        failed = any(page.status in {"ocr_unavailable", "page_error", "ocr_empty"} for page in pages)
        status = "partial" if failed and any(page.text.strip() for page in pages) else "failed" if failed else "empty" if not any(page.text.strip() for page in pages) else "extracted"
        return ExtractionResult(document_id, version_id, file_name, scope, file_hash, content_fingerprint(pages), status, tuple(pages), language=ocr_language(language))

