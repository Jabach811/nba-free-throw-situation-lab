import copy
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.attempts import classify_game
from tests.test_boxscore import SUMMARY


class AttemptTests(unittest.TestCase):
    def test_second_attempt_retains_prior_miss_and_timeout(self):
        summary = copy.deepcopy(SUMMARY)
        summary["plays"] = [
            {
                "id": "foul",
                "type": {"text": "Shooting Foul"},
                "text": "Shooting foul",
                "team": {"id": "2"},
            },
            {
                "id": "timeout",
                "type": {"text": "Timeout"},
                "text": "Official timeout",
            },
            {
                "id": "ft1",
                "sequenceNumber": "10",
                "type": {"text": "Free Throw"},
                "text": "Home Shooter misses free throw 1 of 2",
                "team": {"id": "1"},
                "participants": [{"athlete": {"id": "11"}}],
                "period": {"number": 4},
                "clock": {"displayValue": "2:00"},
                "awayScore": 90,
                "homeScore": 90,
                "wallclock": "2026-01-01T04:00:00Z",
            },
            {
                "id": "ft2",
                "sequenceNumber": "11",
                "type": {"text": "Free Throw"},
                "text": "Home Shooter makes free throw 2 of 2",
                "team": {"id": "1"},
                "participants": [{"athlete": {"id": "11"}}],
                "period": {"number": 4},
                "clock": {"displayValue": "2:00"},
                "awayScore": 90,
                "homeScore": 91,
                "wallclock": "2026-01-01T04:00:12Z",
            },
        ]

        rows = classify_game(
            {
                "id": "game",
                "date": "2026-01-01T00:00Z",
                "phase": "Regular Season",
            },
            summary,
        )

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["previous_result"], "missed")
        self.assertTrue(rows[0]["timeout_before"])
        self.assertEqual(rows[1]["trip_id"], rows[0]["trip_id"])
        self.assertEqual(rows[1]["score_state"], "tied")


if __name__ == "__main__":
    unittest.main()
