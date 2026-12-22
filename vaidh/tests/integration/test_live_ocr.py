import sys
import unittest
from pathlib import Path

from core.document_processing.catalog import SampleCatalog
from core.document_processing.ocr import TesseractOcr
from core.document_processing.processor import extract_pdf


class LiveOcrTests(unittest.TestCase):
    def test_scan_sample_with_real_tesseract_when_configured(self):
        project_root = Path(__file__).resolve().parents[2]
        pack_root = project_root.parent / "student_pack" / "Applied_AI_Student_Pack"
        catalog = SampleCatalog(pack_root)
        samples = [item for item in catalog.samples if item.document_id == "controlled-ocr-en"]
        if not samples:
            self.skipTest("The optional scan sample is not present.")
        try:
            languages = TesseractOcr().available_languages()
        except Exception as exc:
            self.skipTest(f"Local Tesseract unavailable: {type(exc).__name__}")
        if "eng" not in languages:
            self.skipTest("Tesseract is present but English language data is missing.")
        sample = samples[0]
        result = extract_pdf(sample.path.read_bytes(), sample.name, sample.scope, sample.document_id, sample.version_id, "eng", sample.pages, ocr_provider=TesseractOcr())
        self.assertEqual(result.pages[0].status, "ocr_extracted")
        self.assertTrue(result.pages[0].text.strip())


if __name__ == "__main__":
    unittest.main()
