import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.floor_time import attach_floor_time


class FloorTimeTests(unittest.TestCase):
    def test_tracks_total_minutes_and_current_stint_before_attempt(self):
        summary = {
            "boxscore": {
                "players": [
                    {
                        "team": {"id": "1"},
                        "statistics": [
                            {
                                "athletes": [
                                    {
                                        "athlete": {"id": "11"},
                                        "starter": True,
                                    },
                                    {
                                        "athlete": {"id": "12"},
                                        "starter": False,
                                    },
                                ]
                            }
                        ],
                    }
                ]
            },
            "plays": [
                {
                    "period": {"number": 1},
                    "clock": {"displayValue": "7:00"},
                    "text": "Starter makes free throw 1 of 1",
                },
                {
                    "period": {"number": 1},
                    "clock": {"displayValue": "6:00"},
                    "text": "Bench enters the game for Starter",
                    "team": {"id": "1"},
                    "participants": [
                        {"athlete": {"id": "12"}},
                        {"athlete": {"id": "11"}},
                    ],
                },
                {
                    "period": {"number": 2},
                    "clock": {"displayValue": "10:00"},
                    "text": "Starter enters the game for Bench",
                    "team": {"id": "1"},
                    "participants": [
                        {"athlete": {"id": "11"}},
                        {"athlete": {"id": "12"}},
                    ],
                },
                {
                    "period": {"number": 2},
                    "clock": {"displayValue": "8:00"},
                    "text": "Starter makes free throw 1 of 1",
                },
            ],
        }
        rows = [
            {"event_index": 0, "team_id": "1", "player_id": "11"},
            {"event_index": 3, "team_id": "1", "player_id": "11"},
        ]

        attached = attach_floor_time(rows, summary)

        self.assertEqual(attached[0]["total_floor_seconds_before"], 300)
        self.assertEqual(attached[0]["stint_seconds_before"], 300)
        self.assertEqual(attached[1]["total_floor_seconds_before"], 480)
        self.assertEqual(attached[1]["stint_seconds_before"], 120)
        self.assertEqual(attached[1]["total_minutes_bin"], "0-10")


if __name__ == "__main__":
    unittest.main()
