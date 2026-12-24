import json
import unittest
from pathlib import Path

from core.knowledge_graph.legal_graph import LegalGraph
from core.retrieval.legal_search import LegalSearch
from core.retrieval.task2_inputs import petition_question
from config.paths import student_pack_root
from config.settings import Settings


ROOT = Path(__file__).resolve().parents[2]
PACK = student_pack_root()


class Task2RealCorpusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.search = LegalSearch.from_files(PACK / "data/clean_corpus/documents.jsonl", Settings.from_env().data_dir / "legal_passages.jsonl")

    def test_full_corpus_coverage_offsets_and_source_ids(self):
        self.assertEqual(self.search.coverage()["records"], 244)
        self.assertEqual(self.search.coverage()["words"], 1_000_000)
        self.assertEqual(self.search.coverage()["passages"], 6178)
        records = {x["document_id"]: x["text"] for x in (json.loads(s) for s in (PACK / "data/clean_corpus/documents.jsonl").read_text(encoding="utf-8").splitlines())}
        for passage in self.search.passages:
            source = records[passage.document_id]
            self.assertEqual(source[passage.start:passage.end], passage.text)
            self.assertIn(passage.document_id, passage.source_ref)

    def test_q09_missing_metadata_filter_and_graph_behavior(self):
        query = next(json.loads(x) for x in (PACK / "data/evaluation/retrieval_queries.jsonl").read_text(encoding="utf-8").splitlines() if json.loads(x)["query_id"] == "Q09")
        found = self.search.search(query["question"], "hybrid", {"document_type": query["document_type"]}, 5)
        self.assertTrue(found)
        self.assertEqual(found[0]["passage"].document_id, "statute-contract-extract")
        self.assertIsNone(found[0]["passage"].metadata["court"])
        self.assertIsNone(found[0]["passage"].metadata["decision_date"])
        self.assertEqual(LegalGraph(self.search).retrieve(query["question"], {"document_type": query["document_type"]})["status"], "no_supported_path")

    def test_unfiltered_query_can_show_source_supported_graph_path(self):
        result = LegalGraph(self.search).retrieve("What does Section 74 say about compensation for a penalty?")
        self.assertEqual(result["status"], "retrieved")
        self.assertEqual(result["path"][1], "statute-contract-extract")
        self.assertEqual(result["relation"], "cites Section 74")
        self.assertEqual(result["edge_evidence"].document_id, result["path"][0])
        self.assertTrue("Section 74" in result["edge_evidence"].text or "s. 74" in result["edge_evidence"].text.lower())

    def test_petition_question_is_checked_and_stable(self):
        question, found = petition_question(PACK / "data/matters/matter-a/petition.pdf")
        self.assertTrue(found)
        self.assertIn("no-dues certificate", question)
        self.assertNotIn("A-CEDAR-741", question)


if __name__ == "__main__":
    unittest.main()
