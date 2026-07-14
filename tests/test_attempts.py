import copy
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.attempts import classify_game
from tests.test_boxscore import SUMMARY


class AttemptTests(unittest.TestCase):
    def test_and_one_uses_made_shot_scorer_when_ft_participant_is_wrong(self):
        summary = copy.deepcopy(SUMMARY)
        home_group = summary["boxscore"]["players"][0]["statistics"][0]
        home_group["athletes"].append(
            {
                "athlete": {"id": "12", "displayName": "Made Scorer"},
                "stats": ["20", "1-1"],
            }
        )
        summary["plays"] = [
            {
                "id": "shot",
                "type": {"text": "Layup Shot"},
                "text": "Made Scorer makes layup (Home Shooter assists)",
                "team": {"id": "1"},
                "clock": {"displayValue": "5:00"},
                "participants": [
                    {"athlete": {"id": "12"}},
                    {"athlete": {"id": "11"}},
                ],
            },
            {
                "id": "foul",
                "type": {"text": "Shooting Foul"},
                "text": "Shooting foul",
                "team": {"id": "2"},
                "clock": {"displayValue": "5:00"},
            },
            {
                "id": "ft",
                "type": {"text": "Free Throw - 1 of 1"},
                "text": "Home Shooter misses free throw 1 of 1",
                "team": {"id": "1"},
                "participants": [{"athlete": {"id": "11"}}],
                "period": {"number": 1},
                "clock": {"displayValue": "5:00"},
                "awayScore": 10,
                "homeScore": 10,
            },
        ]

        rows = classify_game(
            {"id": "g", "date": "2026-01-01", "phase": "Regular Season"},
            summary,
        )

        self.assertEqual(rows[0]["player_id"], "11")
        self.assertEqual(rows[0]["attribution_candidate_player_id"], "12")
        self.assertFalse(rows[0]["shooter_corrected"])
        self.assertEqual(rows[0]["source_player_id"], "11")

    def test_one_shot_after_non_shooting_foul_keeps_source_shooter(self):
        summary = copy.deepcopy(SUMMARY)
        summary["plays"] = [
            {
                "id": "shot",
                "type": {"text": "Jump Shot"},
                "text": "Home Shooter makes three point jumper",
                "team": {"id": "1"},
                "participants": [{"athlete": {"id": "11"}}],
                "clock": {"displayValue": "5:00"},
            },
            {
                "id": "foul",
                "type": {"text": "Loose Ball Foul"},
                "text": "Loose ball foul",
                "team": {"id": "2"},
                "clock": {"displayValue": "5:00"},
            },
            {
                "id": "ft",
                "type": {"text": "Free Throw - 1 of 1"},
                "text": "Away Shooter makes free throw 1 of 1",
                "team": {"id": "2"},
                "participants": [{"athlete": {"id": "22"}}],
                "period": {"number": 1},
                "clock": {"displayValue": "5:00"},
                "awayScore": 11,
                "homeScore": 10,
            },
        ]

        rows = classify_game(
            {"id": "g", "date": "2026-01-01", "phase": "Regular Season"},
            summary,
        )

        self.assertEqual(rows[0]["player_id"], "22")
        self.assertFalse(rows[0]["shooter_corrected"])

    def test_removes_stale_duplicate_free_throw_event(self):
        summary = copy.deepcopy(SUMMARY)
        duplicate = {
            "type": {"text": "Free Throw"},
            "text": "Home Shooter makes free throw 1 of 2",
            "team": {"id": "1"},
            "participants": [{"athlete": {"id": "11"}}],
            "period": {"number": 4},
            "clock": {"displayValue": "3:20"},
            "awayScore": 78,
            "homeScore": 79,
        }
        summary["plays"] = [
            dict(duplicate, id="stale", wallclock="2026-01-01T02:47:14Z"),
            {"id": "foul", "text": "Away Shooter shooting foul"},
            dict(duplicate, id="real", wallclock="2026-01-01T05:23:02Z"),
            {
                **duplicate,
                "id": "second",
                "text": "Home Shooter makes free throw 2 of 2",
                "homeScore": 80,
                "wallclock": "2026-01-01T05:23:02Z",
            },
        ]

        rows = classify_game(
            {"id": "g", "date": "2026-01-01", "phase": "Regular Season"},
            summary,
        )

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["event_id"], "real")
        self.assertEqual(rows[0]["source_repair"], "stale duplicate removed")
        self.assertEqual(rows[0]["removed_source_event_id"], "stale")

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
