import argparse
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from nba_ft_lab.cache import JsonCache
from nba_ft_lab.discovery import discover_season


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Discover and cache one complete NBA season inventory."
    )
    parser.add_argument("--season-end-year", type=int, required=True)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    args = parser.parse_args()

    result = discover_season(
        args.root.resolve(),
        args.season_end_year,
        JsonCache(),
    )
    print(json.dumps(result, indent=2))
    return 0 if result["inventory_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
