import unittest

from evals.run import summarize


class RetrievalMetricTests(unittest.TestCase):
    def test_page_metric_is_not_claimed_when_cases_have_no_gold_page(self):
        rows = [{
            "answerable": True,
            "expected_page": None,
            "expected_page_hit_at_k": None,
            "evidence_recall": 1.0,
            "reciprocal_rank": 1.0,
            "full_evidence_hit": True,
            "accepted_full_evidence_hit": True,
            "abstained": False,
        }]
        self.assertIsNone(summarize(rows)["expected_page_hit_rate_at_k"])

    def test_page_metric_scores_only_cases_with_a_gold_page(self):
        rows = [{
            "answerable": True,
            "expected_page": 4,
            "expected_page_hit_at_k": True,
            "evidence_recall": 1.0,
            "reciprocal_rank": 1.0,
            "full_evidence_hit": True,
            "accepted_full_evidence_hit": True,
            "abstained": False,
        }, {
            "answerable": True,
            "expected_page": None,
            "expected_page_hit_at_k": None,
            "evidence_recall": 1.0,
            "reciprocal_rank": 1.0,
            "full_evidence_hit": True,
            "accepted_full_evidence_hit": True,
            "abstained": False,
        }]
        self.assertEqual(summarize(rows)["expected_page_hit_rate_at_k"], 1.0)


if __name__ == "__main__":
    unittest.main()
