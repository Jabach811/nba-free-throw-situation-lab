import json
from collections import Counter
from pathlib import Path

from nba_ft_lab.cache import JsonCache
from nba_ft_lab.schedules import (
    PHASES,
    TEAM_DIRECTORY_URL,
    parse_schedule,
    parse_teams,
    schedule_url,
)


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    temporary.replace(path)


def discover_season(root: Path, season_end_year: int, cache: JsonCache) -> dict:
    raw = root / "raw" / "espn" / str(season_end_year)
    teams = parse_teams(cache.fetch(TEAM_DIRECTORY_URL, raw / "teams.json"))
    games_by_id = {}
    failures = []
    requests = 0

    for team in teams:
        for phase_id in PHASES:
            requests += 1
            try:
                payload = cache.fetch(
                    schedule_url(team.abbreviation, season_end_year, phase_id),
                    raw / "schedules" / team.id / f"{phase_id}.json",
                )
                for game in parse_schedule(payload, phase_id):
                    games_by_id[game.id] = game
            except Exception as error:
                failures.append(
                    {
                        "team_id": team.id,
                        "phase_id": phase_id,
                        "error": str(error),
                    }
                )

    games = sorted(games_by_id.values(), key=lambda game: (game.date, game.id))
    phase_counts = Counter(game.phase for game in games)
    manifest = {
        "season": f"{season_end_year - 1}-{str(season_end_year)[-2:]}",
        "season_end_year": season_end_year,
        "team_count": len(teams),
        "schedule_requests": requests,
        "game_count": len(games),
        "completed_game_count": sum(game.completed for game in games),
        "non_completed_game_count": sum(not game.completed for game in games),
        "phase_counts": {
            name: phase_counts.get(name, 0) for name in PHASES.values()
        },
        "failures": failures,
        "inventory_complete": len(teams) == 30 and not failures,
    }

    _write_json(root / "data" / "teams.json", [team.to_dict() for team in teams])
    _write_json(root / "data" / "games.json", [game.to_dict() for game in games])
    _write_json(root / "data" / "discovery-manifest.json", manifest)
    return manifest
