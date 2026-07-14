import io
import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.cache import JsonCache


class Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class CacheTests(unittest.TestCase):
    def test_fetch_writes_json_then_reuses_cache(self):
        calls = []

        def opener(request, timeout):
            calls.append((request.full_url, timeout))
            return Response(json.dumps({"ok": True}).encode("utf-8"))

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "raw" / "payload.json"
            cache = JsonCache(opener=opener, retries=1)

            self.assertEqual(cache.fetch("https://example.test/data", path), {"ok": True})
            self.assertEqual(cache.fetch("https://example.test/data", path), {"ok": True})
            self.assertEqual(len(calls), 1)
            self.assertFalse(path.with_suffix(".json.tmp").exists())


if __name__ == "__main__":
    unittest.main()
