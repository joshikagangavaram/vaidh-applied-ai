import tempfile
import unittest
from pathlib import Path

from tests.unit.test_document_processing import make_pdf
from core.document_processing.service import DocumentService
from core.document_processing.store import DocumentStore
from core.document_processing.ocr import OcrUnavailableError


class DocumentStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = DocumentStore(Path(self.temp.name) / "data")
        self.service = DocumentService(self.store)

    def tearDown(self):
        self.temp.cleanup()

    def test_exact_and_same_content_duplicates_are_distinguished(self):
        first_bytes = make_pdf(["Original source text."], "one")
        first = self.service.ingest("original.pdf", first_bytes, "public")
        exact = self.service.ingest("renamed-copy.pdf", first_bytes, "public")
        self.assertEqual(exact.registration.duplicate.kind, "exact_file")
        same_text_different_bytes = make_pdf(["Original source text."], "two")
        normalized = self.service.ingest("same-text.pdf", same_text_different_bytes, "public")
        self.assertEqual(normalized.registration.duplicate.kind, "same_content")
        different = self.service.ingest("different.pdf", make_pdf(["Different content."]), "public")
        self.assertIsNone(different.registration.duplicate)
        aliases = self.store.list_aliases("public", first.registration.document_id, first.registration.version_id)
        self.assertIn("renamed-copy.pdf", aliases)
        self.assertIn("same-text.pdf", aliases)

    def test_versions_preserve_old_source_and_are_scope_isolated(self):
        original_bytes = make_pdf(["Version one passage: old date."])
        original = self.service.ingest("response_v1.pdf", original_bytes, "matter-a", document_id="response", version_id="v1")
        corrected_bytes = make_pdf(["Version two passage: corrected date."])
        corrected = self.service.ingest("response_v2.pdf", corrected_bytes, "matter-a", document_id="response", version_id="v2", parent_version_id="v1")
        self.assertEqual([v["version_id"] for v in self.store.list_versions("matter-a", "response")], ["v1", "v2"])
        self.assertEqual(self.store.get_pdf_bytes("matter-a", "response", "v1"), original_bytes)
        self.assertEqual(self.store.get_pages("matter-a", "response", "v1")[0]["text"].strip(), "Version one passage: old date.")
        self.assertEqual(corrected.registration.document_id, "response")
        self.assertEqual(self.store.list_documents("matter-b"), [])
        with self.assertRaises(FileNotFoundError):
            self.store.get_pdf_bytes("matter-b", "response", "v1")
        with self.assertRaises(PermissionError):
            self.store.list_documents("matter-c")

    def test_version_write_never_overwrites_existing_version(self):
        self.service.ingest("v1.pdf", make_pdf(["one"]), "matter-a", document_id="doc", version_id="v1")
        with self.assertRaises(FileExistsError):
            self.service.ingest("v1.pdf", make_pdf(["two"]), "matter-a", document_id="doc", version_id="v1")

    def test_ocr_retry_updates_derivative_text_but_preserves_original_pdf(self):
        from tests.unit.test_document_processing import StaticOcr, make_scanned_pdf
        original = make_scanned_pdf()
        failing = DocumentService(self.store, StaticOcr(error=OcrUnavailableError("not installed")))
        created = failing.ingest("scan.pdf", original, "public", "hin", document_id="scan", version_id="v1")
        self.assertEqual(created.extraction.pages[0].status, "ocr_unavailable")
        self.assertEqual(self.store.get_pages("public", "scan", "v1")[0]["text"], "")
        retry_service = DocumentService(self.store, StaticOcr("recognized Hindi sample"))
        retried = retry_service.reprocess_page_with_ocr("scan", "v1", "public", 1, "hin")
        self.assertEqual(retried.extraction.pages[0].status, "ocr_extracted")
        self.assertEqual(self.store.get_pages("public", "scan", "v1")[0]["text"], "recognized Hindi sample")
        self.assertEqual(self.store.get_pdf_bytes("public", "scan", "v1"), original)


if __name__ == "__main__":
    unittest.main()
