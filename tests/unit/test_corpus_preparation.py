import json
import tempfile
import unittest
from pathlib import Path

from core.document_processing.corpus import prepare_corpus_passages


class CorpusPreparationTests(unittest.TestCase):
    def test_derived_passages_preserve_source_and_page_offsets(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "documents.jsonl"
            output = root / "derived" / "passages.jsonl"
            record = {"document_id": "public-act", "text": "x" * 300, "page_map": [{"page": 31, "offset_start": 100, "offset_end": 250}]}
            original = json.dumps(record) + "\n"
            source.write_text(original, encoding="utf-8")
            result = prepare_corpus_passages(source, output, max_chars=150, overlap=20)
            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual((result.record_count, result.source_words), (1, 1))
            self.assertGreater(len(rows), 1)
            self.assertEqual(source.read_text(encoding="utf-8"), original)
            self.assertTrue(any(row["page_range"] == [31, 31] for row in rows))
            for row in rows:
                self.assertEqual(record["text"][row["offset_start"]:row["offset_end"]], row["text"])
                self.assertEqual(row["offset_unit"], "Unicode code points, zero-based, end-exclusive; document-global")

    def test_refuses_to_overwrite_source(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "corpus.jsonl"
            path.write_text("{}\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                prepare_corpus_passages(path, path)


if __name__ == "__main__":
    unittest.main()
