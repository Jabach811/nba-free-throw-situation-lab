import json
import time
import urllib.request
from pathlib import Path
from typing import Callable


class JsonCache:
    def __init__(
        self,
        opener: Callable = urllib.request.urlopen,
        retries: int = 3,
        timeout: float = 30.0,
        retry_delay: float = 1.0,
    ):
        self.opener = opener
        self.retries = retries
        self.timeout = timeout
        self.retry_delay = retry_delay

    def fetch(self, url: str, path: Path) -> dict:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))

        request = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 NBA-FT-Situation-Lab/0.1"},
        )
        last_error = None
        for attempt in range(self.retries):
            try:
                with self.opener(request, timeout=self.timeout) as response:
                    payload = json.load(response)
                path.parent.mkdir(parents=True, exist_ok=True)
                temporary = path.with_suffix(path.suffix + ".tmp")
                temporary.write_text(json.dumps(payload), encoding="utf-8")
                temporary.replace(path)
                return payload
            except Exception as error:
                last_error = error
                if attempt + 1 < self.retries:
                    time.sleep(self.retry_delay * (attempt + 1))

        raise RuntimeError(f"Could not fetch {url}: {last_error}") from last_error
