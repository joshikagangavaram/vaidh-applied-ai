import unittest
from core.knowledge_graph.legal_graph import LegalGraph
from core.retrieval.legal_search import LegalSearch, Passage


class Task2GraphTests(unittest.TestCase):
    def setUp(self):
        self.judgment = Passage("j1", "sc-796c056cd27c4167", "source", "The court applied Section 74 and held reasonable compensation cannot exceed the penalty.", 200, 285, None, {"court": "Supreme Court of India", "decision_date": "1990-01-01", "document_type": "judgment"})
        self.statute = Passage("s1", "statute-contract-extract", "source", "Section 74: reasonable compensation not exceeding the named penalty.", 11960, 12025, [31, 31], {"court": None, "decision_date": None, "document_type": "statutory_extract"})
        self.search = LegalSearch([self.judgment, self.statute], 2, 20)
        self.graph = LegalGraph(self.search)

    def test_edge_and_path_keep_exact_supporting_passage(self):
        result = self.graph.retrieve("Section 74 penalty compensation")
        self.assertEqual(result["status"], "retrieved")
        self.assertEqual(result["path"], [self.judgment.document_id, self.statute.document_id])
        self.assertIs(result["edge_evidence"], self.judgment)
        self.assertEqual(result["passages"][1].start, 11960)

    def test_filters_apply_to_graph_source_and_target(self):
        q09_filter = {"document_type": "statutory_extract", "court": None, "decision_date_to": None}
        self.assertEqual(self.graph.retrieve("Section 74 penalty", q09_filter)["status"], "no_supported_path")
        self.assertEqual(self.search.search("Section 74 penalty", "hybrid", q09_filter)[0]["passage"].document_id, self.statute.document_id)
        self.assertIsNone(self.statute.metadata["court"])
        self.assertIsNone(self.statute.metadata["decision_date"])

    def test_ambiguous_or_unrelated_question_does_not_force_a_path(self):
        result = self.graph.retrieve("unrelated workplace retirement dispute")
        self.assertEqual(result["status"], "no_supported_path")
        self.assertEqual(result["path"], [])


if __name__ == "__main__":
    unittest.main()
