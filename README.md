# NBA Free Throw Situation Lab

An auditable NBA free-throw context tracker for the complete 2025–26 season.

This foundation slice discovers the league schedule, caches the raw ESPN responses, deduplicates games shared by two team schedules, and writes a normalized season inventory. It does not download or classify free-throw play-by-play yet.

## Discover the 2025–26 season

```powershell
python scripts/download_season.py --season-end-year 2026
```

The season ending year `2026` represents the 2025–26 season. Regular Season, Play-In, and Playoffs are kept as separate phases.

## Generated inventory

The command writes:

- `data/teams.json`: normalized NBA team directory.
- `data/games.json`: one row per eligible game, deduplicated across team schedules.
- `data/discovery-manifest.json`: team, request, phase, game, completed/non-completed, and failure counts.
- `raw/espn/2026/`: immutable source responses used to build the inventory.

Rerunning the command reads valid cached responses instead of downloading them again. Derived inventory files are rebuilt atomically from the cache.

This phase proves that the season inventory is complete. Play-by-play download, free-throw classification, box-score reconciliation, summaries, and the standalone HTML dashboard are delivered by later build phases.
