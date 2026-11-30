import unittest

from evals.compare_retrieval import bm25_rank, reciprocal_rank_fusion


class RetrievalBaselineTests(unittest.TestCase):
    def setUp(self):
        self.rows = [
            {"chunk_id": "a", "text": "Use the company VPN for internal systems.", "source": "security.txt"},
            {"chunk_id": "b", "text": "Managers approve software access requests.", "source": "access.txt"},
            {"chunk_id": "c", "text": "Employees may work remotely three days weekly.", "source": "remote.txt"},
        ]

    def test_bm25_ranks_exact_policy_terms_first(self):
        results = bm25_rank("Who approves software access?", self.rows, 2)
        self.assertEqual(results[0]["chunk_id"], "b")
        self.assertGreater(results[0]["rank_score"], 0)

    def test_reciprocal_rank_fusion_combines_both_lists_without_duplicates(self):
        first = [self.rows[0], self.rows[1]]
        second = [self.rows[1], self.rows[2]]
        results = reciprocal_rank_fusion(first, second, limit=3)
        self.assertEqual(len({row["chunk_id"] for row in results}), 3)
        self.assertEqual(results[0]["chunk_id"], "b")

    def test_bm25_returns_no_results_when_there_are_no_shared_terms(self):
        self.assertEqual(bm25_rank("volcanic eruptions", self.rows, 5), [])


if __name__ == "__main__":
    unittest.main()
