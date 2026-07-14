import argparse
import json
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from nba_ft_lab.ledger import build_ledger


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build and reconcile the NBA free throw attempt ledger."
    )
    parser.add_argument("--season-end-year", type=int, required=True)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    result = build_ledger(
        args.root.resolve(),
        args.season_end_year,
        args.workers,
        args.limit,
    )
    print(json.dumps(result, indent=2))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
