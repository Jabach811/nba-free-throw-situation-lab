import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.dashboard_data import build_dashboard_data


class DashboardDataTests(unittest.TestCase):
    def test_nests_player_summaries_under_team_and_includes_league(self):
        base = {
            "made": True,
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
        attempts = [
            {**base, "team_id": "1", "player_id": "11", "player_name": "One"},
            {
                **base,
                "team_id": "1",
                "player_id": "12",
                "player_name": "Two",
                "made": False,
            },
        ]

        result = build_dashboard_data(
            attempts,
            [{"id": "1", "name": "Atlanta Hawks", "abbreviation": "ATL"}],
            {"season": "2025-26", "games_reconciled": 1322},
        )

        self.assertEqual(result["league"]["overall"]["attempts"], 2)
        self.assertEqual(result["teams"][0]["name"], "Atlanta Hawks")
        self.assertEqual(len(result["teams"][0]["players"]), 2)
        self.assertEqual(result["teams"][0]["players"][0]["summary"]["overall"]["attempts"], 1)


if __name__ == "__main__":
    unittest.main()
