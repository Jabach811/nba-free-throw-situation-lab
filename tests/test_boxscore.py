import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.boxscore import (
    extract_boxscore,
    extract_player_free_throw_totals,
    extract_team_context,
    extract_team_free_throw_totals,
)


SUMMARY = {
    "header": {
        "competitions": [
            {
                "competitors": [
                    {
                        "id": "1",
                        "homeAway": "home",
                        "team": {
                            "id": "1",
                            "displayName": "Atlanta Hawks",
                            "abbreviation": "ATL",
                        },
                    },
                    {
                        "id": "2",
                        "homeAway": "away",
                        "team": {
                            "id": "2",
                            "displayName": "Boston Celtics",
                            "abbreviation": "BOS",
                        },
                    },
                ]
            }
        ]
    },
    "boxscore": {
        "teams": [
            {
                "team": {"id": "1"},
                "statistics": [
                    {
                        "name": "freeThrowsMade-freeThrowsAttempted",
                        "displayValue": "4-5",
                    }
                ],
            },
            {
                "team": {"id": "2"},
                "statistics": [
                    {
                        "name": "freeThrowsMade-freeThrowsAttempted",
                        "displayValue": "2-2",
                    }
                ],
            },
        ],
        "players": [
            {
                "team": {"id": "1"},
                "statistics": [
                    {
                        "keys": ["minutes", "freeThrowsMade-freeThrowsAttempted"],
                        "athletes": [
                            {
                                "athlete": {
                                    "id": "11",
                                    "displayName": "Home Shooter",
                                },
                                "stats": ["30", "4-5"],
                            }
                        ],
                    }
                ],
            },
            {
                "team": {"id": "2"},
                "statistics": [
                    {
                        "keys": ["minutes", "freeThrowsMade-freeThrowsAttempted"],
                        "athletes": [
                            {
                                "athlete": {
                                    "id": "22",
                                    "displayName": "Away Shooter",
                                },
                                "stats": ["25", "2-2"],
                            }
                        ],
                    }
                ],
            },
        ]
    },
}


class BoxscoreTests(unittest.TestCase):
    def test_extracts_both_teams_and_opponents(self):
        players, expected = extract_boxscore(SUMMARY)
        context = extract_team_context(SUMMARY)

        self.assertEqual(players[("1", "11")], "Home Shooter")
        self.assertEqual(expected[("2", "22")], 2)
        self.assertEqual(context["1"]["opponent"], "BOS")
        self.assertEqual(context["2"]["venue"], "away")

    def test_extracts_official_make_and_attempt_totals(self):
        players = extract_player_free_throw_totals(SUMMARY)
        teams = extract_team_free_throw_totals(SUMMARY)

        self.assertEqual(players[("1", "11")], {"makes": 4, "attempts": 5})
        self.assertEqual(teams["2"], {"makes": 2, "attempts": 2})


if __name__ == "__main__":
    unittest.main()
