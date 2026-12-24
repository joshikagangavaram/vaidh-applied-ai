
"""Source-grounded extraction and comparison for Client A payment evidence."""
from __future__ import annotations

import re
from pathlib import Path

import pymupdf

from config.paths import student_pack_root


def _read_pdf(path: Path) -> list[dict]:
    """Extract native PDF text while preserving page numbers and offsets."""
    pages = []
    with pymupdf.open(path) as pdf:
        for number, page in enumerate(pdf, start=1):
            text = page.get_text()
            pages.append({
                "page": number,
                "text": text,
                "source_file": path.relative_to(student_pack_root()).as_posix(),
            })
    return pages


def _find_sentence(pages: list[dict], pattern: str) -> dict | None:
    """Return the first matching sentence and its exact page-text offsets."""
    regex = re.compile(pattern, re.IGNORECASE)

    for page in pages:
        match = regex.search(page["text"])
        if match:
            return {
                "page": page["page"],
                "offset_start": match.start(),
                "offset_end": match.end(),
                "exact_text": match.group(),
                "source_file": page["source_file"],
                "offset_representation": "native_pdf_page_text",
            }
    return None


def _document_reference(document_id: str, version_id: str,
                        evidence: dict | None) -> dict | None:
    if evidence is None:
        return None
    return {
        "document_id": document_id,
        "version_id": version_id,
        **evidence,
    }


def extract_client_a_payment_evidence() -> dict:
    """Extract payment assertions from the supplied Client A PDFs."""
    root = student_pack_root() / "data" / "matters" / "matter-a"

    files = {
        "petition": ("petition.pdf", "matter-a-petition", "v1"),
        "response_v1": ("response_v1.pdf", "matter-a-response", "v1"),
        "response_v2": ("response_v2.pdf", "matter-a-response", "v2"),
    }

    extracted = {}

    for key, (filename, document_id, version_id) in files.items():
        path = root / filename
        if not path.is_file():
            raise FileNotFoundError(f"Required source document missing: {filename}")

        pages = _read_pdf(path)
        extracted[key] = {
            "document_id": document_id,
            "version_id": version_id,
            "pages": pages,
        }

    petition = extracted["petition"]
    response_v1 = extracted["response_v1"]
    response_v2 = extracted["response_v2"]

    petition_pages = petition["pages"]
    v1_pages = response_v1["pages"]
    v2_pages = response_v2["pages"]

    # Each value is located from the selected source document itself.
    petition_amount = _find_sentence(
        petition_pages,
        r"The petitioner says it has received only INR 80,000\."
    )
    petition_missing_date = _find_sentence(
       petition_pages,
       r"The\s+petition does not state the date of the INR 80,000 receipt\."
    )
    v1_status = _find_sentence(
        v1_pages,
        r"The respondent says payment was completed in full\."
    )
    v1_payment = _find_sentence(
        v1_pages,
        r"It states that INR 480,000 was paid on\s+28 March 2026\."
    )
    v2_payment = _find_sentence(
        v2_pages,
        r"It states that INR 480,000 was paid on\s+30 March 2026\."
    )

    if not all((petition_amount, petition_missing_date,
                v1_status, v1_payment, v2_payment)):
        raise ValueError(
            "One or more expected payment statements could not be "
            "located in the source PDFs. Review extraction before proceeding."
        )

    def ref(key: str, evidence: dict) -> dict:
        item = extracted[key]
        return _document_reference(
            item["document_id"], item["version_id"], evidence
        )

    return {
        "matter_id": "matter-a",
        "active_response_at_start": "v1",
        "fields": [
            {
                "field": "payment_status",
                "petition": {
                    "value": "partial_payment_asserted",
                    "evidence": ref("petition", petition_amount),
                },
                "response_v1": {
                    "value": "full_payment_asserted",
                    "evidence": ref("response_v1", v1_status),
                },
                "comparison": "conflicting_assertions_no_court_finding",
            },
            {
                "field": "amount_paid",
                "petition": {
                    "value": 80000,
                    "currency": "INR",
                    "evidence": ref("petition", petition_amount),
                },
                "response_v1": {
                    "value": 480000,
                    "currency": "INR",
                    "evidence": ref("response_v1", v1_payment),
                },
                "comparison": "conflicting_assertions_no_court_finding",
            },
            {
                "field": "payment_date",
                "petition": {
                    "value": None,
                    "status": "missing",
                    "evidence": ref("petition", petition_missing_date),
                },
                "response_v1": {
                    "value": "2026-03-28",
                    "evidence": ref("response_v1", v1_payment),
                },
                "comparison": "one_missing_one_asserted",
            },
        ],
        "revision_check": {
            "document_id": "matter-a-response",
            "apply_later": "v2",
            "old_version": "v1",
            "changed_asserted_payment_date": "2026-03-30",
            "evidence": ref("response_v2", v2_payment),
            "note": (
                "The later response revises the asserted date. "
                "It does not independently establish that payment occurred."
            ),
        },
    }
