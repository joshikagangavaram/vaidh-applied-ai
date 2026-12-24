import unittest
from core.retrieval.legal_search import LegalSearch, Passage


class Task2SearchTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            Passage("p1", "case-1", "source", "Section 74 allows reasonable compensation not exceeding the named penalty.", 100, 173, None, {"court": "Supreme Court of India", "decision_date": "2000-01-01", "document_type": "judgment"}),
            Passage("p2", "case-2", "source", "The contractor supplied a no dues certificate after payment and requested arbitration.", 0, 81, None, {"court": "Supreme Court of India", "decision_date": "2010-01-01", "document_type": "judgment"}),
            Passage("p3", "statute-contract-extract", "source", "Section 74 reasonable compensation shall not exceed the stipulated penalty.", 50, 125, [31, 31], {"court": None, "decision_date": None, "document_type": "statutory_extract"}),
        ]
        self.search = LegalSearch(self.rows, 3, 50)

    def test_sparse_dense_hybrid_rank_passage_and_keep_source_reference(self):
        for method in ("sparse", "dense", "hybrid"):
            result = self.search.search("Section 74 reasonable compensation penalty", method, limit=2)
            self.assertEqual(result[0]["passage"].document_id, "case-1")
            self.assertEqual(result[0]["passage"].start, 100)
            self.assertEqual(result[0]["passage"].end, 173)
            self.assertIn("case-1", result[0]["passage"].source_ref)

    def test_court_date_and_document_type_filters(self):
        self.assertEqual([x["passage"].document_id for x in self.search.search("certificate", "sparse", {"decision_date_to": "2005-12-31"})], [])
        filtered = self.search.search("Section 74 compensation", "hybrid", {"document_type": "statutory_extract"})
        self.assertEqual([x["passage"].document_id for x in filtered], ["statute-contract-extract"])
        self.assertEqual(self.search.search("Section 74", "sparse", {"court": "Supreme Court of India", "document_type": "statutory_extract"}), [])

    def test_public_index_does_not_contain_private_client_records(self):
        self.assertTrue(all(not x.document_id.startswith(("matter-a", "matter-b")) for x in self.search.passages))


if __name__ == "__main__":
    unittest.main()
