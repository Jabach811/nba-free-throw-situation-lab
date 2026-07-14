import csv
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from nba_ft_lab.attempts import classify_game
from nba_ft_lab.boxscore import (
    extract_boxscore,
    extract_player_free_throw_totals,
    extract_team_free_throw_totals,
)
from nba_ft_lab.cache import JsonCache
from nba_ft_lab.dashboard_data import build_dashboard_data
from nba_ft_lab.floor_time import attach_floor_time
from nba_ft_lab.repairs import (
    apply_source_overrides,
    repair_missing_first_attempts,
    repair_shooter_attributions,
)
from nba_ft_lab.validation import aggregate_trips, validate_game


def load_completed_games(root: Path, limit: int | None = None) -> list[dict]:
    games = json.loads((root / "data" / "games.json").read_text(encoding="utf-8"))
    completed = sorted(
        (game for game in games if game.get("completed")),
        key=lambda game: (game.get("date", ""), str(game.get("id", ""))),
    )
    return completed[:limit] if limit is not None else completed


def _summary_path(root: Path, season_end_year: int, game_id: str) -> Path:
    return (
        root
        / "raw"
        / "espn"
        / str(season_end_year)
        / "games"
        / f"{game_id}.json"
    )


def download_summaries(
    root: Path,
    season_end_year: int,
    games: list[dict],
    workers: int,
    cache: JsonCache,
) -> list[dict]:
    failures = []

    def fetch(game: dict) -> None:
        game_id = str(game["id"])
        cache.fetch(
            "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/"
            f"summary?event={game_id}",
            _summary_path(root, season_end_year, game_id),
        )

    with ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        futures = {executor.submit(fetch, game): game for game in games}
        for future in as_completed(futures):
            game = futures[future]
            try:
                future.result()
            except Exception as error:
                failures.append({"game_id": str(game["id"]), "error": str(error)})
    return sorted(failures, key=lambda item: item["game_id"])


def _write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    temporary.replace(path)


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = []
    for row in rows:
        for field in row:
            if field not in fields:
                fields.append(field)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", newline="", encoding="utf-8-sig") as handle:
        if fields:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    temporary.replace(path)


def build_ledger(
    root: Path,
    season_end_year: int,
    workers: int = 6,
    limit: int | None = None,
) -> dict:
    games = load_completed_games(root, limit)
    download_failures = download_summaries(
        root,
        season_end_year,
        games,
        workers,
        JsonCache(),
    )
    attempts = []
    validations = []
    parse_failures = []
    source_repairs = []
    player_boxscore_gaps = []
    overrides_path = root / "config" / "source-overrides.json"
    source_overrides = (
        json.loads(overrides_path.read_text(encoding="utf-8"))
        if overrides_path.exists()
        else []
    )

    for game in games:
        game_id = str(game["id"])
        path = _summary_path(root, season_end_year, game_id)
        if not path.exists():
            continue
        try:
            summary = json.loads(path.read_text(encoding="utf-8"))
            _, expected = extract_boxscore(summary)
            player_totals = extract_player_free_throw_totals(summary)
            team_totals = extract_team_free_throw_totals(summary)
            game_attempts = classify_game(game, summary)
            game_attempts, external_repairs = apply_source_overrides(
                game_attempts, source_overrides
            )
            game_attempts, attribution_repairs = repair_shooter_attributions(
                game_attempts, player_totals
            )
            game_attempts, inferred_repairs = repair_missing_first_attempts(
                game_attempts, player_totals
            )
            game_attempts = attach_floor_time(game_attempts, summary)
            attempts.extend(game_attempts)
            validation = validate_game(
                game_id, game_attempts, expected, team_totals
            )
            validations.append(validation)
            player_boxscore_gaps.extend(
                {"game_id": game_id, **gap}
                for gap in validation["player_boxscore_gaps"]
            )
            source_repairs.extend(
                {
                    "game_id": game_id,
                    "attempt_id": row.get("attempt_id", ""),
                    "repair": row.get("source_repair", ""),
                    "evidence": row.get("repair_evidence", ""),
                }
                for row in game_attempts
                if row.get("source_repair")
            )
        except Exception as error:
            parse_failures.append({"game_id": game_id, "error": str(error)})

    trips = aggregate_trips(attempts)
    data_dir = root / "data"
    _write_csv(data_dir / "free_throw_attempts.csv", attempts)
    _write_csv(data_dir / "free_throw_trips.csv", trips)
    _write_json(data_dir / "game-validations.json", validations)

    reconciliation_mismatches = [
        validation for validation in validations if not validation["passed"]
    ]
    anomaly_count = sum(bool(row.get("anomaly")) for row in attempts)
    all_failures = sorted(
        download_failures + parse_failures,
        key=lambda item: item["game_id"],
    )
    manifest = {
        "schema_version": "1.0",
        "season": f"{season_end_year - 1}-{str(season_end_year)[-2:]}",
        "season_end_year": season_end_year,
        "limited": limit is not None,
        "games_requested": len(games),
        "games_downloaded": sum(
            _summary_path(root, season_end_year, str(game["id"])).exists()
            for game in games
        ),
        "games_reconciled": sum(item["passed"] for item in validations),
        "game_failures": all_failures,
        "reconciliation_mismatches": reconciliation_mismatches,
        "classification_anomalies": anomaly_count,
        "floor_time_unresolved": sum(
            row.get("floor_time_confidence") != "high" for row in attempts
        ),
        "source_repairs": source_repairs,
        "player_boxscore_gaps": player_boxscore_gaps,
        "attempts": len(attempts),
        "makes": sum(bool(row["made"]) for row in attempts),
        "trips": len(trips),
        "players_with_attempts": len({row["player_id"] for row in attempts}),
        "teams_with_attempts": len({row["team_id"] for row in attempts}),
        "complete": (
            not all_failures
            and len(validations) == len(games)
            and not reconciliation_mismatches
            and not anomaly_count
        ),
    }
    _write_json(data_dir / "ledger-manifest.json", manifest)
    teams = json.loads((data_dir / "teams.json").read_text(encoding="utf-8"))
    _write_json(
        data_dir / "dashboard-data.json",
        build_dashboard_data(attempts, teams, manifest),
    )
    return manifest
