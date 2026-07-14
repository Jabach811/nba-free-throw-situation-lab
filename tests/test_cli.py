import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_download_season_help_describes_required_year(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "download_season.py"), "--help"],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--season-end-year", result.stdout)
        self.assertIn("--root", result.stdout)

    def test_build_ledger_help_exposes_sample_and_worker_controls(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "build_ledger.py"), "--help"],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--workers", result.stdout)
        self.assertIn("--limit", result.stdout)


if __name__ == "__main__":
    unittest.main()
