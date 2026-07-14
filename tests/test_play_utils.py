import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.play_utils import classify_trip_type, clock_seconds_remaining


class PlayUtilityTests(unittest.TestCase):
    def test_decimal_clock_is_seconds_remaining(self):
        self.assertEqual(clock_seconds_remaining("39.1"), 39.1)

    def test_technical_evidence_beats_one_shot_inference(self):
        prior = [{"text": "Technical foul on Team"}]

        self.assertEqual(
            classify_trip_type(prior, 1, "Technical Free Throw")[0],
            "technical",
        )

    def test_one_shot_after_made_field_goal_is_and_one(self):
        prior = [
            {"text": "Player makes 2-pt layup"},
            {"text": "Shooting foul"},
        ]

        self.assertEqual(
            classify_trip_type(prior, 1, "Free Throw 1 of 1")[0],
            "and-one",
        )


if __name__ == "__main__":
    unittest.main()
