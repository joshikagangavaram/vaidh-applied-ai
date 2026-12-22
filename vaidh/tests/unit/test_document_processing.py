import io
import unittest

import pymupdf
from PIL import Image
from unittest.mock import patch

from core.document_processing.entities import extract_entities
from core.document_processing.ocr import OcrLanguageUnavailableError, OcrUnavailableError, TesseractOcr
from core.document_processing.passages import segment_corpus_text, segment_pages
from core.document_processing.processor import content_fingerprint, extract_pdf


def make_pdf(pages: list[str], title: str = "Synthetic") -> bytes:
    document = pymupdf.open()
    for text in pages:
        page = document.new_page()
        if text:
            page.insert_text((72, 72), text)
    document.set_metadata({"title": title})
    data = document.tobytes()
    document.close()
    return data


def make_scanned_pdf() -> bytes:
    image_buffer = io.BytesIO()
    Image.new("RGB", (120, 80), "white").save(image_buffer, format="PNG")
    document = pymupdf.open()
    page = document.new_page()
    page.insert_image(pymupdf.Rect(40, 40, 400, 280), stream=image_buffer.getvalue())
    data = document.tobytes()
    document.close()
    return data


class StaticOcr:
    def __init__(self, text: str = "Recognized local test text", error: Exception | None = None):
        self.text = text
        self.error = error
        self.calls: list[str] = []

    def recognize(self, page, language: str) -> str:
        self.calls.append(language)
        if self.error:
            raise self.error
        return self.text


class DocumentProcessingTests(unittest.TestCase):
    def test_native_multi_page_extraction_keeps_page_numbers(self):
        pdf = make_pdf(["First page source.", "Second page source."])
        result = extract_pdf(pdf, "two-pages.pdf", "public", "doc-1", "v1")
        self.assertEqual(result.status, "extracted")
        self.assertEqual([page.page_number for page in result.pages], [1, 2])
        self.assertIn("First page", result.pages[0].text)
        self.assertIn("Second page", result.pages[1].text)
        self.assertEqual(result.pages[0].source_ref, "vaidh://public/doc-1/v1/page/1")

    def test_empty_page_and_invalid_selection_are_not_silently_dropped(self):
        result = extract_pdf(make_pdf([""]), "blank.pdf", "public", "doc", "v1")
        self.assertEqual((result.status, result.pages[0].status, result.pages[0].method), ("empty", "empty", "none"))
        bad = extract_pdf(make_pdf(["one"]), "one.pdf", "public", "doc", "v1", page_numbers=[2])
        self.assertEqual(bad.status, "invalid_page_selection")

    def test_malformed_unsupported_oversized_and_encrypted_pdfs(self):
        self.assertEqual(extract_pdf(b"not pdf", "x.pdf", "public", "d", "v1").status, "unsupported")
        self.assertEqual(extract_pdf(b"%PDF-1.7 broken", "x.pdf", "public", "d", "v1").status, "malformed")
        valid = make_pdf(["text"])
        self.assertEqual(extract_pdf(valid, "x.pdf", "public", "d", "v1", max_bytes=5).status, "too_large")
        document = pymupdf.open()
        document.new_page().insert_text((72, 72), "secret")
        encrypted = document.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="user", owner_pw="owner")
        document.close()
        self.assertEqual(extract_pdf(encrypted, "locked.pdf", "public", "d", "v1").status, "encrypted")

    def test_scanned_page_uses_ocr_and_preserves_failure(self):
        scanned = make_scanned_pdf()
        provider = StaticOcr("actual test double transcription", None)
        success = extract_pdf(scanned, "scan.pdf", "public", "scan", "v1", "hin", ocr_provider=provider)
        self.assertEqual(success.pages[0].status, "ocr_extracted")
        self.assertEqual(provider.calls, ["hin"])
        failed = extract_pdf(scanned, "scan.pdf", "public", "scan", "v2", "eng", ocr_provider=StaticOcr(error=OcrUnavailableError("engine missing")))
        self.assertEqual(failed.pages[0].status, "ocr_unavailable")
        self.assertIn("engine missing", failed.pages[0].error)
        without_provider = extract_pdf(scanned, "scan.pdf", "public", "scan", "v3")
        self.assertEqual(without_provider.pages[0].status, "ocr_unavailable")

    def test_entities_use_exact_page_local_spans(self):
        text = "Dr. Meera Nair of Aster Components Ltd. paid INR 80,000 on 28 March 2026 under Section 74 of Indian Contract Act, 1872."
        entities = extract_entities(text, "doc", "v1", "matter-a", 2)
        by_type = {kind: [item for item in entities if item.entity_type == kind] for kind in {item.entity_type for item in entities}}
        expected = {"PERSON": "Meera Nair", "ORGANIZATION": "Aster Components Ltd", "AMOUNT": "INR 80,000", "DATE": "28 March 2026"}
        for kind, exact in expected.items():
            entity = next(item for item in by_type[kind] if item.text == exact)
            self.assertEqual(text[entity.start:entity.end], exact)
            self.assertEqual(entity.confidence, None)
            self.assertIn("matter-a/doc/v1/page/2#char=", entity.source_ref)
        legal = [item.text for item in by_type["LEGAL_REFERENCE"]]
        self.assertIn("Section 74", legal)
        self.assertIn("Indian Contract Act, 1872", legal)

    def test_entity_spans_exclude_paragraph_markers_and_keep_repeats_and_attribution(self):
        first = "P1. Aster Components paid INR 80,000 on 12 February 2026. Aster Components paid INR 80,000."
        first_entities = extract_entities(first, "matter", "v1", "matter-a", 1)
        orgs = [entity for entity in first_entities if entity.entity_type == "ORGANIZATION"]
        amounts = [entity for entity in first_entities if entity.entity_type == "AMOUNT"]
        self.assertEqual([item.text for item in orgs], ["Aster Components", "Aster Components"])
        self.assertEqual([item.text for item in amounts], ["INR 80,000", "INR 80,000"])
        for item in first_entities:
            self.assertEqual(first[item.start:item.end], item.text)
            self.assertEqual((item.document_id, item.version_id, item.scope, item.page_number), ("matter", "v1", "matter-a", 1))
        second = "P2. Section 74 applies on 13 February 2026."
        second_entities = extract_entities(second, "matter", "v1", "matter-a", 2)
        self.assertIn("Section 74", [item.text for item in second_entities])
        self.assertTrue(all(item.page_number == 2 for item in second_entities))

    def test_hindi_amount_span_is_preserved_exactly(self):
        text = "\u0915\u0941\u0932 \u0930\u093e\u0936\u093f 4,80,000 \u0930\u0941\u092a\u092f\u0947 \u0939\u0948\u0964"
        entities = extract_entities(text, "doc-hi", "v1", "public", 1)
        amount = next(item for item in entities if item.entity_type == "AMOUNT")
        self.assertEqual(amount.text, "4,80,000 \u0930\u0941\u092a\u092f\u0947")
        self.assertEqual(text[amount.start:amount.end], amount.text)

    def test_content_fingerprint_is_whitespace_and_unicode_normalized(self):
        one = extract_pdf(make_pdf(["  Café\n  case  "]), "a.pdf", "public", "a", "v1")
        two = extract_pdf(make_pdf(["Café case"]), "b.pdf", "public", "b", "v1")
        self.assertEqual(one.content_fingerprint, two.content_fingerprint)
        self.assertNotEqual(one.file_sha256, two.file_sha256)
        case_changed = extract_pdf(make_pdf(["CAFÉ CASE"]), "c.pdf", "public", "c", "v1")
        self.assertNotEqual(two.content_fingerprint, case_changed.content_fingerprint)

    def test_pdf_and_corpus_passages_keep_offsets_and_ids(self):
        text = ("First sentence. Second sentence.\n\n" * 30) + "End."
        page_result = extract_pdf(make_pdf([text]), "long.pdf", "public", "doc", "v1")
        passages = segment_pages(page_result.pages, max_chars=180, overlap=20)
        self.assertGreater(len(passages), 1)
        for passage in passages:
            self.assertEqual(page_result.pages[0].text[passage.start:passage.end], passage.text)
            self.assertTrue(passage.passage_id.startswith("passage-"))
            self.assertEqual(passage.page_range, (1, 1))
        corpus_text = "0123456789" * 60
        mapped = segment_corpus_text("statute", corpus_text, [{"page": 31, "offset_start": 100, "offset_end": 300}], max_chars=150, overlap=20)
        self.assertTrue(any(passage.page_range == (31, 31) for passage in mapped))
        for passage in mapped:
            self.assertEqual(corpus_text[passage.start:passage.end], passage.text)

    def test_tesseract_missing_binary_is_reported(self):
        with self.assertRaises(OcrUnavailableError):
            TesseractOcr(executable="vaidh-no-such-tesseract.exe").available_languages()

    def test_tesseract_missing_language_data_is_explicit(self):
        import subprocess
        with pymupdf.open(stream=make_scanned_pdf(), filetype="pdf") as pdf:
            completed = subprocess.CompletedProcess(["tesseract"], 0, "List of available languages (1):\neng\n", "")
            with patch("core.document_processing.ocr.subprocess.run", return_value=completed):
                with self.assertRaises(OcrLanguageUnavailableError):
                    TesseractOcr(executable="tesseract").recognize(pdf[0], "hin")


if __name__ == "__main__":
    unittest.main()
