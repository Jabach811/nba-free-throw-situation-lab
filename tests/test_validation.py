import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.validation import aggregate_trips, validate_game


class ValidationTests(unittest.TestCase):
    def test_reports_player_and_team_mismatch(self):
        attempts = [
            {
                "game_id": "g",
                "team_id": "1",
                "player_id": "11",
                "trip_id": "t",
                "made": True,
            }
        ]

        result = validate_game("g", attempts, {("1", "11"): 2})

        self.assertFalse(result["passed"])
        self.assertEqual(result["player_mismatches"][0]["actual"], 1)
        self.assertEqual(result["team_mismatches"][0]["expected"], 2)

    def test_accepts_documented_player_boxscore_gap_when_team_total_reconciles(self):
        attempts = [
            {"team_id": "1", "player_id": "11"},
            {"team_id": "1", "player_id": "12"},
            {"team_id": "1", "player_id": "12"},
        ]

        result = validate_game(
            "g",
            attempts,
            {("1", "11"): 1},
            {"1": {"makes": 2, "attempts": 3}},
        )

        self.assertTrue(result["passed"])
        self.assertEqual(result["player_boxscore_gaps"][0]["player_id"], "12")
        self.assertEqual(result["player_boxscore_gaps"][0]["attempts"], 2)

    def test_aggregates_attempt_sequence(self):
        common = {
            "trip_id": "t",
            "game_id": "g",
            "team_id": "1",
            "team": "ATL",
            "player_id": "11",
            "player_name": "Shooter",
            "phase": "Regular Season",
            "period": 1,
            "clock": "1:00",
            "trip_type": "shooting",
            "trip_length": 2,
            "interruptions": "",
        }
        attempts = [
            dict(common, event_index=1, made=False),
            dict(common, event_index=2, made=True),
        ]

        self.assertEqual(aggregate_trips(attempts)[0]["result_sequence"], "X-M")


if __name__ == "__main__":
    unittest.main()
