import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.repairs import (
    apply_source_overrides,
    repair_missing_first_attempts,
    repair_shooter_attributions,
)


class RepairTests(unittest.TestCase):
    def test_applies_documented_external_source_override_to_whole_trip(self):
        rows = [
            {
                "attempt_id": "a1",
                "game_id": "g",
                "trip_id": "t",
                "team_id": "1",
                "player_id": "11",
                "player_name": "Wrong Source",
            },
            {
                "attempt_id": "a2",
                "game_id": "g",
                "trip_id": "t",
                "team_id": "1",
                "player_id": "11",
                "player_name": "Wrong Source",
            },
        ]
        overrides = [
            {
                "game_id": "g",
                "trip_id": "t",
                "player_id": "12",
                "player_name": "Official Shooter",
                "source_url": "https://example.com/official-book.pdf",
            }
        ]

        repaired, repairs = apply_source_overrides(rows, overrides)

        self.assertEqual({row["player_id"] for row in repaired}, {"12"})
        self.assertEqual(repaired[0]["source_player_id"], "11")
        self.assertEqual(repairs[0]["repair"], "official source override")

    def test_corrects_direct_candidate_only_when_official_totals_support_it(self):
        row = {
            "attempt_id": "a",
            "trip_id": "t",
            "team_id": "1",
            "player_id": "11",
            "player_name": "Source",
            "made": True,
            "attribution_candidate_player_id": "12",
            "attribution_candidate_player_name": "Scorer",
        }

        rows, repairs = repair_shooter_attributions(
            [row],
            {
                ("1", "11"): {"makes": 0, "attempts": 0},
                ("1", "12"): {"makes": 1, "attempts": 1},
            },
        )

        self.assertEqual(rows[0]["player_id"], "12")
        self.assertEqual(rows[0]["source_player_id"], "11")
        self.assertTrue(rows[0]["shooter_corrected"])
        self.assertEqual(repairs[0]["repair"], "shooter attribution corrected")

    def test_reassigns_unique_whole_trip_but_leaves_ambiguous_trips(self):
        rows = [
            {
                "attempt_id": f"a{i}",
                "trip_id": trip,
                "team_id": "1",
                "player_id": "11",
                "player_name": "Source",
                "made": made,
                "attribution_candidate_player_id": "",
            }
            for i, (trip, made) in enumerate(
                [("one", False), ("two", False), ("two", True)]
            )
        ]
        totals = {
            ("1", "11"): {"makes": 0, "attempts": 1},
            ("1", "12"): {"makes": 1, "attempts": 2},
        }

        repaired, _ = repair_shooter_attributions(rows, totals)

        self.assertEqual([row["player_id"] for row in repaired], ["11", "12", "12"])

    def test_infers_missing_first_attempt_from_official_player_total(self):
        second = {
            "attempt_id": "g-20",
            "trip_id": "t",
            "team_id": "1",
            "player_id": "11",
            "venue": "home",
            "event_index": 20,
            "attempt_number": 2,
            "trip_length": 2,
            "position": "2 of 2",
            "made": True,
            "previous_result": "",
            "away_score_before": 10,
            "home_score_before": 11,
            "score_margin_before": 1,
            "score_state": "leading",
            "period": 2,
            "clock": "4:00",
            "description": "Shooter makes free throw 2 of 2",
        }

        rows, repairs = repair_missing_first_attempts(
            [second],
            {("1", "11"): {"makes": 2, "attempts": 2}},
        )

        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[0]["made"])
        self.assertEqual(rows[0]["attempt_number"], 1)
        self.assertEqual(rows[0]["home_score_before"], 10)
        self.assertEqual(rows[1]["previous_result"], "made")
        self.assertEqual(repairs[0]["repair"], "missing first attempt inferred")


if __name__ == "__main__":
    unittest.main()
