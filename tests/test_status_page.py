import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class StatusPageTests(unittest.TestCase):
    def test_pages_entry_point_is_self_contained_and_honest(self):
        page = (ROOT / "index.html").read_text(encoding="utf-8")

        self.assertEqual(len(re.findall(r"<h1\b", page, flags=re.IGNORECASE)), 1)
        self.assertIn('name="viewport"', page)
        self.assertIn("1,322", page)
        self.assertIn("4 postponed", page)
        self.assertIn("Dashboard is the next build phase", page)
        self.assertNotRegex(page, r"<(?:script|link)[^>]+https?://")


if __name__ == "__main__":
    unittest.main()
