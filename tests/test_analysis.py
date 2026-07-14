import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.analysis import summarize_attempts


class AnalysisTests(unittest.TestCase):
    def test_builds_breakdowns_and_plain_language_findings(self):
        rows = []
        for index in range(10):
            rows.append(
                {
                    "made": index < 8,
                    "phase": "Regular Season",
                    "trip_type": "shooting",
                    "position": "1 of 2",
                    "previous_result": "",
                    "interrupted": False,
                    "interruptions": "",
                    "period_label": "Q1",
                    "clutch": False,
                    "score_state": "tied",
                    "total_minutes_bin": "0-10",
                    "stint_minutes_bin": "0-10",
                    "venue": "home",
                }
            )
        for index in range(10):
            rows.append(
                {
                    **rows[0],
                    "made": index < 5,
                    "trip_type": "technical",
                    "position": "1 of 1",
                    "interrupted": True,
                    "interruptions": "timeout",
                }
            )

        summary = summarize_attempts(rows)

        self.assertEqual(summary["overall"]["attempts"], 20)
        self.assertEqual(summary["overall"]["makes"], 13)
        self.assertEqual(summary["breakdowns"]["trip_type"][0]["attempts"], 10)
        self.assertTrue(any("shooting" in item for item in summary["analysis"]))
        self.assertTrue(any("interrupted" in item for item in summary["analysis"]))


if __name__ == "__main__":
    unittest.main()
