import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.discovery import discover_season


class FakeCache:
    def fetch(self, url, path):
        if "teams?" in url:
            return {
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
                                    },
                                    {
                                        "team": {
                                            "id": "2",
                                            "slug": "boston-celtics",
                                            "abbreviation": "BOS",
                                            "displayName": "Boston Celtics",
                                        }
                                    },
                                ]
                            }
                        ]
                    }
                ]
            }

        phase = int(url.rsplit("=", 1)[1])
        if phase == 2:
            return {
                "events": [
                    {
                        "id": "shared",
                        "date": "2025-10-21T23:30Z",
                        "seasonType": {"type": 2},
                        "status": {"type": {"completed": True}},
                    }
                ]
            }
        return {"events": []}


class DiscoveryTests(unittest.TestCase):
    def test_discovery_deduplicates_shared_games_and_writes_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            result = discover_season(Path(directory), 2026, FakeCache())

            self.assertEqual(result["team_count"], 2)
            self.assertEqual(result["game_count"], 1)
            self.assertEqual(result["phase_counts"]["Regular Season"], 1)
            self.assertEqual(result["non_completed_game_count"], 0)
            manifest = json.loads(
                (Path(directory) / "data" / "discovery-manifest.json").read_text()
            )
            self.assertEqual(manifest["schedule_requests"], 6)


if __name__ == "__main__":
    unittest.main()
