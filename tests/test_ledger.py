import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.ledger import build_ledger, load_completed_games
from tests.test_boxscore import SUMMARY


class LedgerTests(unittest.TestCase):
    def test_load_completed_games_skips_postponed_and_honors_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            (root / "data" / "games.json").write_text(
                json.dumps(
                    [
                        {
                            "id": "1",
                            "completed": True,
                            "date": "2025-01-01",
                            "phase": "Regular Season",
                        },
                        {
                            "id": "2",
                            "completed": False,
                            "date": "2025-01-02",
                            "phase": "Regular Season",
                        },
                        {
                            "id": "3",
                            "completed": True,
                            "date": "2025-01-03",
                            "phase": "Regular Season",
                        },
                    ]
                ),
                encoding="utf-8",
            )

            games = load_completed_games(root, limit=1)

            self.assertEqual([game["id"] for game in games], ["1"])

    def test_build_ledger_uses_cached_summary_and_writes_outputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            game = {
                "id": "game",
                "completed": True,
                "date": "2026-01-01T00:00Z",
                "phase": "Regular Season",
            }
            (root / "data" / "games.json").write_text(
                json.dumps([game]), encoding="utf-8"
            )
            (root / "data" / "teams.json").write_text(
                json.dumps(
                    [
                        {"id": "1", "name": "Atlanta Hawks", "abbreviation": "ATL"},
                        {"id": "2", "name": "Boston Celtics", "abbreviation": "BOS"},
                    ]
                ),
                encoding="utf-8",
            )
            summary = copy.deepcopy(SUMMARY)
            summary["boxscore"]["players"][0]["statistics"][0]["athletes"][0][
                "stats"
            ] = ["30", "1-1"]
            summary["boxscore"]["players"][1]["statistics"][0]["athletes"][0][
                "stats"
            ] = ["25", "0-0"]
            summary["boxscore"]["teams"][0]["statistics"][0]["displayValue"] = "1-1"
            summary["boxscore"]["teams"][1]["statistics"][0]["displayValue"] = "0-0"
            summary["plays"] = [
                {
                    "id": "ft",
                    "sequenceNumber": "1",
                    "type": {"text": "Free Throw"},
                    "text": "Home Shooter makes free throw 1 of 1",
                    "team": {"id": "1"},
                    "participants": [{"athlete": {"id": "11"}}],
                    "period": {"number": 1},
                    "clock": {"displayValue": "1:00"},
                    "awayScore": 0,
                    "homeScore": 1,
                }
            ]
            game_path = root / "raw" / "espn" / "2026" / "games" / "game.json"
            game_path.parent.mkdir(parents=True)
            game_path.write_text(json.dumps(summary), encoding="utf-8")

            result = build_ledger(root, 2026, workers=1)

            self.assertTrue(result["complete"])
            self.assertEqual(result["attempts"], 1)
            self.assertTrue((root / "data" / "free_throw_attempts.csv").exists())


if __name__ == "__main__":
    unittest.main()
