import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class StatusPageTests(unittest.TestCase):
    def test_pages_entry_point_is_self_contained_dashboard(self):
        page = (ROOT / "index.html").read_text(encoding="utf-8")

        self.assertEqual(len(re.findall(r"<h1\b", page, flags=re.IGNORECASE)), 1)
        self.assertIn('name="viewport"', page)
        self.assertIn("1,322", page)
        self.assertIn("62,296", page)
        self.assertIn('id="team-nav"', page)
        self.assertIn('id="dimension-select"', page)
        self.assertIn('id="dashboard-data"', page)
        self.assertIn("Total minutes played", page)
        self.assertIn("Current stint length", page)
        self.assertNotRegex(page, r"<(?:script|link)[^>]+https?://")


if __name__ == "__main__":
    unittest.main()
