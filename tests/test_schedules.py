import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.models import Game, Team
from nba_ft_lab.schedules import parse_schedule, parse_teams, schedule_url


class RecordTests(unittest.TestCase):
    def test_records_serialize_with_stable_keys(self):
        team = Team("1", "atlanta-hawks", "ATL", "Atlanta Hawks")
        game = Game("401", "2025-10-21T23:30Z", 2, "Regular Season", True)

        self.assertEqual(team.to_dict()["abbreviation"], "ATL")
        self.assertEqual(game.to_dict()["phase"], "Regular Season")
        self.assertTrue(game.to_dict()["completed"])


class ScheduleParserTests(unittest.TestCase):
    def test_schedule_url_uses_lowercase_short_abbreviation(self):
        url = schedule_url("ATL", 2026, 2)

        self.assertIn("/teams/atl/schedule", url)

    def test_parse_teams_reads_nested_espn_directory(self):
        payload = {
            "sports": [
                {
                    "leagues": [
                        {
                            "teams": [
                                {
                                    "team": {
                                        "id": "1",
                                        "slug": "atlanta-hawks",
                                        "abbreviation": "ATL",
                                        "displayName": "Atlanta Hawks",
                                    }
                                }
                            ]
                        }
                    ]
                }
            ]
        }

        self.assertEqual(parse_teams(payload)[0].name, "Atlanta Hawks")

    def test_parse_schedule_accepts_only_requested_eligible_phase(self):
        payload = {
            "events": [
                {
                    "id": "401",
                    "date": "2025-10-21T23:30Z",
                    "seasonType": {"type": 2},
                    "competitions": [
                        {"status": {"type": {"completed": True}}}
                    ],
                },
                {
                    "id": "pre",
                    "date": "2025-10-01T23:30Z",
                    "seasonType": {"type": 1},
                    "status": {"type": {"completed": True}},
                },
            ]
        }

        games = parse_schedule(payload, 2)

        self.assertEqual([game.id for game in games], ["401"])
        self.assertEqual(games[0].phase, "Regular Season")
        self.assertTrue(games[0].completed)


if __name__ == "__main__":
    unittest.main()
