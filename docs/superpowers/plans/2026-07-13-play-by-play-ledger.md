# NBA Play-by-Play Ledger Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Download every completed 2025–26 NBA game summary once and produce a reconciled league-wide ledger of free-throw attempts and trips.

**Architecture:** Extend the existing standard-library package with separate box-score, play classification, validation, and ledger orchestration modules. The downloader uses the existing atomic JSON cache with bounded parallelism; parsing stays deterministic and sequential after download so failures remain easy to reproduce. The final ledger is released only when each player and team attempt count agrees with the game box score and classification anomalies are zero.

**Tech Stack:** Python 3.11+, standard library (`csv`, `concurrent.futures`, `dataclasses`, `datetime`, `json`, `pathlib`, `re`, `unittest`).

## Global Constraints

- Season ending year `2026` means the 2025–26 season.
- Read only completed games from `data/games.json`; preserve postponed records in the discovery inventory.
- Include Regular Season, Play-In, and Playoffs and keep phase labels separate.
- Download each game summary once to `raw/espn/2026/games/<game_id>.json` and reuse valid cache files.
- Use play-array indexes for chronological joins; retain ESPN sequence numbers only as source evidence.
- Treat attempt position, trip type, interruption, game context, and later workload joins as overlapping dimensions.
- Count interruption labels only between the initiating foul/play and the free-throw attempt.
- Compare parsed attempts with every player’s box-score FTA and each team’s summed FTA.
- Surface mismatches and ambiguous records; never force reconciliation silently.
- This phase does not yet compute player stints, written findings, or dashboard aggregates.

---

## File Map

- `src/nba_ft_lab/play_utils.py`: clocks, timestamps, text normalization, and trip-type evidence.
- `src/nba_ft_lab/boxscore.py`: all-team player maps, expected attempts, and game context.
- `src/nba_ft_lab/attempts.py`: free-throw trip and attempt classification for one game.
- `src/nba_ft_lab/validation.py`: player/team reconciliation and anomaly reporting.
- `src/nba_ft_lab/ledger.py`: concurrent cache fill, deterministic parse pass, CSV/JSON outputs, and manifest.
- `scripts/build_ledger.py`: operator CLI with `--workers` and `--limit` controls.
- `tests/test_play_utils.py`: clock and trip-type rules.
- `tests/test_boxscore.py`: all-team box-score extraction.
- `tests/test_attempts.py`: sequencing, prior result, interruptions, score state, and technical attempts.
- `tests/test_validation.py`: player/team mismatch detection.
- `tests/test_ledger.py`: completed-game filtering and sample manifest behavior.

### Task 1: Play utilities and trip-type evidence

**Files:**
- Create: `src/nba_ft_lab/play_utils.py`
- Create: `tests/test_play_utils.py`

**Interfaces:**
- Produces: `clock_seconds_remaining(clock: str) -> float`.
- Produces: `parse_timestamp(value: str | None) -> datetime | None`.
- Produces: `play_text(play: dict) -> str`.
- Produces: `classify_trip_type(prior: list[dict], trip_length: int, current_text: str) -> tuple[str, str]` where the second value is concise evidence.

- [ ] **Step 1: Write failing utility tests**

```python
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.play_utils import classify_trip_type, clock_seconds_remaining


class PlayUtilityTests(unittest.TestCase):
    def test_decimal_clock_is_seconds_remaining(self):
        self.assertEqual(clock_seconds_remaining("39.1"), 39.1)

    def test_technical_evidence_beats_one_shot_inference(self):
        prior = [{"text": "Technical foul on Team"}]
        self.assertEqual(classify_trip_type(prior, 1, "Technical Free Throw")[0], "technical")

    def test_one_shot_after_made_field_goal_is_and_one(self):
        prior = [{"text": "Player makes 2-pt layup"}, {"text": "Shooting foul"}]
        self.assertEqual(classify_trip_type(prior, 1, "Free Throw 1 of 1")[0], "and-one")
```

- [ ] **Step 2: Run tests and confirm the module is missing**

Run: `python -m unittest tests.test_play_utils -v`

Expected: import failure for `nba_ft_lab.play_utils`.

- [ ] **Step 3: Implement minimal utilities**

```python
from datetime import datetime


def clock_seconds_remaining(clock: str) -> float:
    if not clock:
        return 0.0
    if ":" not in clock:
        return float(clock)
    minutes, seconds = clock.split(":", 1)
    return int(minutes) * 60 + float(seconds)


def parse_timestamp(value: str | None):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def play_text(play: dict) -> str:
    return f"{play.get('type', {}).get('text', '')} {play.get('text', '')}".strip()


def classify_trip_type(prior: list[dict], trip_length: int, current_text: str):
    evidence_text = " | ".join([play_text(play) for play in prior] + [current_text]).lower()
    for label, needles in (
        ("technical", ("technical free throw", "technical foul")),
        ("defensive-three-seconds", ("defensive 3", "defensive three")),
        ("transition-take", ("take foul",)),
        ("clear-path", ("clear path",)),
        ("flagrant", ("flagrant",)),
        ("away-from-play", ("away from play",)),
    ):
        needle = next((value for value in needles if value in evidence_text), None)
        if needle:
            return label, needle
    made_shot = any(
        "free throw" not in play_text(play).lower()
        and (" makes " in f" {play_text(play).lower()} " or "made shot" in play_text(play).lower())
        for play in prior
    )
    if trip_length == 1 and made_shot:
        return "and-one", "one shot after made field goal"
    return "shooting", "structured free throw sequence"
```

- [ ] **Step 4: Run utility tests**

Run: `python -m unittest tests.test_play_utils -v`

Expected: three passing tests.

- [ ] **Step 5: Commit utilities**

```powershell
git add -- src/nba_ft_lab/play_utils.py tests/test_play_utils.py
git commit -m "feat: add free throw play utilities"
```

### Task 2: All-team box-score extraction

**Files:**
- Create: `src/nba_ft_lab/boxscore.py`
- Create: `tests/test_boxscore.py`

**Interfaces:**
- Produces: `extract_boxscore(summary: dict) -> tuple[dict[tuple[str, str], str], dict[tuple[str, str], int]]`.
- Produces: `extract_team_context(summary: dict) -> dict[str, dict]` keyed by team ID with `team_name`, `abbreviation`, `venue`, `opponent_id`, and `opponent`.

- [ ] **Step 1: Write a failing all-team extraction test**

```python
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.boxscore import extract_boxscore, extract_team_context


SUMMARY = {
    "header": {"competitions": [{"competitors": [
        {"id": "1", "homeAway": "home", "team": {"id": "1", "displayName": "Atlanta Hawks", "abbreviation": "ATL"}},
        {"id": "2", "homeAway": "away", "team": {"id": "2", "displayName": "Boston Celtics", "abbreviation": "BOS"}},
    ]}]},
    "boxscore": {"players": [
        {"team": {"id": "1"}, "statistics": [{
            "keys": ["minutes", "freeThrowsMade-freeThrowsAttempted"],
            "athletes": [{"athlete": {"id": "11", "displayName": "Home Shooter"}, "stats": ["30", "4-5"]}],
        }]},
        {"team": {"id": "2"}, "statistics": [{
            "keys": ["minutes", "freeThrowsMade-freeThrowsAttempted"],
            "athletes": [{"athlete": {"id": "22", "displayName": "Away Shooter"}, "stats": ["25", "2-2"]}],
        }]},
    ]},
}


class BoxscoreTests(unittest.TestCase):
    def test_extracts_both_teams_and_opponents(self):
        players, expected = extract_boxscore(SUMMARY)
        context = extract_team_context(SUMMARY)
        self.assertEqual(players[("1", "11")], "Home Shooter")
        self.assertEqual(expected[("2", "22")], 2)
        self.assertEqual(context["1"]["opponent"], "BOS")
        self.assertEqual(context["2"]["venue"], "away")
```

- [ ] **Step 2: Run the box-score test and confirm failure**

Run: `python -m unittest tests.test_boxscore -v`

Expected: import failure for `nba_ft_lab.boxscore`.

- [ ] **Step 3: Implement extraction**

```python
def extract_boxscore(summary: dict):
    players, expected = {}, {}
    for block in summary.get("boxscore", {}).get("players", []):
        team_id = str(block.get("team", {}).get("id"))
        for group in block.get("statistics", []):
            keys = group.get("keys", [])
            ft_index = keys.index("freeThrowsMade-freeThrowsAttempted") if "freeThrowsMade-freeThrowsAttempted" in keys else None
            for entry in group.get("athletes", []):
                athlete = entry.get("athlete", {})
                player_id = str(athlete.get("id"))
                players[(team_id, player_id)] = athlete.get("displayName", athlete.get("shortName", player_id))
                if ft_index is not None and len(entry.get("stats", [])) > ft_index:
                    value = entry["stats"][ft_index]
                    expected[(team_id, player_id)] = int(value.rsplit("-", 1)[-1]) if "-" in value else 0
    return players, expected


def extract_team_context(summary: dict):
    competitors = summary.get("header", {}).get("competitions", [{}])[0].get("competitors", [])
    result = {}
    for competitor in competitors:
        team = competitor.get("team", competitor)
        team_id = str(competitor.get("id", team.get("id")))
        opponent = next(item for item in competitors if str(item.get("id", item.get("team", {}).get("id"))) != team_id)
        opponent_team = opponent.get("team", opponent)
        result[team_id] = {
            "team_name": team.get("displayName", ""),
            "abbreviation": team.get("abbreviation", ""),
            "venue": competitor.get("homeAway", ""),
            "opponent_id": str(opponent.get("id", opponent_team.get("id"))),
            "opponent": opponent_team.get("abbreviation", ""),
        }
    return result
```

- [ ] **Step 4: Run box-score and full tests**

Run: `python -m unittest tests.test_boxscore -v`

Expected: one passing test.

- [ ] **Step 5: Commit extraction**

```powershell
git add -- src/nba_ft_lab/boxscore.py tests/test_boxscore.py
git commit -m "feat: extract league game box scores"
```

### Task 3: Attempt and trip classification

**Files:**
- Create: `src/nba_ft_lab/attempts.py`
- Create: `tests/test_attempts.py`

**Interfaces:**
- Consumes: `extract_boxscore`, `extract_team_context`, `clock_seconds_remaining`, `parse_timestamp`, `play_text`, and `classify_trip_type`.
- Produces: `classify_game(game: dict, summary: dict) -> list[dict]`.
- Produces one row per observed free throw with stable `attempt_id`, `trip_id`, `game_id`, team/player identity, sequence context, game context, interruption flags, result, confidence, and anomaly.

- [ ] **Step 1: Write a failing two-shot sequencing test**

```python
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.attempts import classify_game
from tests.test_boxscore import SUMMARY


class AttemptTests(unittest.TestCase):
    def test_second_attempt_retains_prior_miss_and_timeout(self):
        summary = dict(SUMMARY)
        summary["plays"] = [
            {"id": "foul", "type": {"text": "Shooting Foul"}, "text": "Shooting foul", "team": {"id": "2"}},
            {"id": "timeout", "type": {"text": "Timeout"}, "text": "Official timeout"},
            {"id": "ft1", "sequenceNumber": "10", "type": {"text": "Free Throw"}, "text": "Home Shooter misses free throw 1 of 2", "team": {"id": "1"}, "participants": [{"athlete": {"id": "11"}}], "period": {"number": 4}, "clock": {"displayValue": "2:00"}, "awayScore": 90, "homeScore": 90, "wallclock": "2026-01-01T04:00:00Z"},
            {"id": "ft2", "sequenceNumber": "11", "type": {"text": "Free Throw"}, "text": "Home Shooter makes free throw 2 of 2", "team": {"id": "1"}, "participants": [{"athlete": {"id": "11"}}], "period": {"number": 4}, "clock": {"displayValue": "2:00"}, "awayScore": 90, "homeScore": 91, "wallclock": "2026-01-01T04:00:12Z"},
        ]
        rows = classify_game({"id": "game", "date": "2026-01-01T00:00Z", "phase": "Regular Season"}, summary)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["previous_result"], "missed")
        self.assertTrue(rows[0]["timeout_before"])
        self.assertEqual(rows[1]["trip_id"], rows[0]["trip_id"])
        self.assertEqual(rows[1]["score_state"], "tied")
```

- [ ] **Step 2: Run attempt test and confirm failure**

Run: `python -m unittest tests.test_attempts -v`

Expected: import failure for `nba_ft_lab.attempts`.

- [ ] **Step 3: Implement the classifier**

Implement `FT_RE = re.compile(r"(\d+)\s+of\s+(\d+)", re.I)` and a single chronological loop over `summary["plays"]`. For each free-throw play:

```python
combined = play_text(play)
match = FT_RE.search(combined)
number, length = map(int, match.groups()) if match else (1, 1)
participant_ids = [str(item.get("athlete", {}).get("id")) for item in play.get("participants", [])]
team_id = str(play.get("team", {}).get("id"))
player_id = next((pid for pid in participant_ids if (team_id, pid) in players), participant_ids[0] if participant_ids else "")
```

Start a trip when `number == 1` or no state exists for `(team_id, player_id)`. Examine only the prior 12 plays, locate the most recent foul, and collect timeout, replay/challenge, and substitution labels after that initiating play. Compute score before the attempt by subtracting one point from the shooter’s side when the attempt was made. Set clutch when period is at least four, clock is five minutes or less, and absolute pre-attempt margin is five or less. An explicit technical free throw without a sequence label is a high-confidence one-shot attempt; other missing labels produce `anomaly: "missing sequence label"`.

The row must contain at least:

```python
{
    "attempt_id": f"{game_id}-{event_index}", "trip_id": state["trip_id"],
    "game_id": game_id, "date": game["date"][:10], "phase": game["phase"],
    "team_id": team_id, "team": context[team_id]["abbreviation"],
    "opponent_id": context[team_id]["opponent_id"], "opponent": context[team_id]["opponent"],
    "venue": context[team_id]["venue"], "player_id": player_id, "player_name": players[(team_id, player_id)],
    "event_id": play.get("id", ""), "event_index": event_index,
    "source_sequence": play.get("sequenceNumber", ""), "period": period,
    "period_label": f"Q{period}" if period <= 4 else f"OT{period - 4}", "clock": clock,
    "made": made, "attempt_number": number, "trip_length": length, "position": f"{number} of {length}",
    "previous_result": state["previous"], "trip_type": state["trip_type"],
    "trip_type_evidence": state["evidence"], "interruptions": ";".join(state["interruptions"]),
    "timeout_before": "timeout" in state["interruptions"],
    "review_before": "review/challenge" in state["interruptions"],
    "substitution_before": "substitution" in state["interruptions"],
    "interrupted": bool(state["interruptions"]), "score_margin_before": margin,
    "score_state": "tied" if margin == 0 else "leading" if margin > 0 else "trailing",
    "clutch": period >= 4 and clock_seconds_remaining(clock) <= 300 and abs(margin) <= 5,
    "description": play.get("text", ""), "confidence": confidence, "anomaly": anomaly,
}
```

- [ ] **Step 4: Run attempt and full tests**

Run: `python -m unittest tests.test_attempts -v`

Expected: one passing test.

- [ ] **Step 5: Commit classification**

```powershell
git add -- src/nba_ft_lab/attempts.py tests/test_attempts.py
git commit -m "feat: classify league free throw attempts"
```

### Task 4: Reconciliation and trip aggregation

**Files:**
- Create: `src/nba_ft_lab/validation.py`
- Create: `tests/test_validation.py`

**Interfaces:**
- Produces: `validate_game(game_id: str, attempts: list[dict], expected: dict[tuple[str, str], int]) -> dict`.
- Produces: `aggregate_trips(attempts: list[dict]) -> list[dict]`.

- [ ] **Step 1: Write failing reconciliation tests**

```python
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.validation import aggregate_trips, validate_game


class ValidationTests(unittest.TestCase):
    def test_reports_player_and_team_mismatch(self):
        attempts = [{"game_id": "g", "team_id": "1", "player_id": "11", "trip_id": "t", "made": True}]
        result = validate_game("g", attempts, {("1", "11"): 2})
        self.assertFalse(result["passed"])
        self.assertEqual(result["player_mismatches"][0]["actual"], 1)
        self.assertEqual(result["team_mismatches"][0]["expected"], 2)

    def test_aggregates_attempt_sequence(self):
        attempts = [
            {"trip_id": "t", "game_id": "g", "team_id": "1", "player_id": "11", "player_name": "Shooter", "phase": "Regular Season", "period": 1, "clock": "1:00", "trip_type": "shooting", "trip_length": 2, "interruptions": "", "made": False},
            {"trip_id": "t", "game_id": "g", "team_id": "1", "player_id": "11", "player_name": "Shooter", "phase": "Regular Season", "period": 1, "clock": "1:00", "trip_type": "shooting", "trip_length": 2, "interruptions": "", "made": True},
        ]
        self.assertEqual(aggregate_trips(attempts)[0]["result_sequence"], "X-M")
```

- [ ] **Step 2: Run validation tests and confirm failure**

Run: `python -m unittest tests.test_validation -v`

Expected: import failure for `nba_ft_lab.validation`.

- [ ] **Step 3: Implement reconciliation and aggregation**

Use `Counter((row["team_id"], row["player_id"]) for row in attempts)` for player counts and a second counter grouped by team. Compare the union of observed players and expected players with official attempts greater than zero. Return player mismatches, team mismatches, actual/expected totals, and `passed` only when both mismatch lists are empty.

Group trips by `trip_id`, sort values by `event_index` when present, and emit makes, attempts, expected trip length, result sequence, type, phase, period, clock, player, team, and interruption labels.

- [ ] **Step 4: Run validation and full tests**

Run: `python -m unittest tests.test_validation -v`

Expected: two passing tests.

- [ ] **Step 5: Commit reconciliation**

```powershell
git add -- src/nba_ft_lab/validation.py tests/test_validation.py
git commit -m "feat: reconcile free throw ledger"
```

### Task 5: Resumable league ledger builder and CLI

**Files:**
- Create: `src/nba_ft_lab/ledger.py`
- Create: `scripts/build_ledger.py`
- Create: `tests/test_ledger.py`
- Modify: `README.md`

**Interfaces:**
- Produces: `load_completed_games(root: Path, limit: int | None = None) -> list[dict]`.
- Produces: `download_summaries(root: Path, season_end_year: int, games: list[dict], workers: int, cache: JsonCache) -> list[dict]` failure records.
- Produces: `build_ledger(root: Path, season_end_year: int, workers: int = 6, limit: int | None = None) -> dict`.
- Writes `data/free_throw_attempts.csv`, `data/free_throw_trips.csv`, `data/game-validations.json`, and `data/ledger-manifest.json`.

- [ ] **Step 1: Write a failing completed-game filter test**

```python
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from nba_ft_lab.ledger import load_completed_games


class LedgerTests(unittest.TestCase):
    def test_load_completed_games_skips_postponed_and_honors_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "data").mkdir()
            (root / "data" / "games.json").write_text(json.dumps([
                {"id": "1", "completed": True, "date": "2025-01-01", "phase": "Regular Season"},
                {"id": "2", "completed": False, "date": "2025-01-02", "phase": "Regular Season"},
                {"id": "3", "completed": True, "date": "2025-01-03", "phase": "Regular Season"},
            ]))
            self.assertEqual([game["id"] for game in load_completed_games(root, limit=1)], ["1"])
```

- [ ] **Step 2: Run ledger test and confirm failure**

Run: `python -m unittest tests.test_ledger -v`

Expected: import failure for `nba_ft_lab.ledger`.

- [ ] **Step 3: Implement the cache fill and output pass**

`load_completed_games` reads and date-sorts completed records before applying the optional limit. `download_summaries` uses `ThreadPoolExecutor(max_workers=workers)` and `JsonCache.fetch` with one unique path per game. It records `{game_id, error}` instead of aborting the batch.

`build_ledger` then parses cached games in sorted order:

```python
for game in games:
    path = root / "raw" / "espn" / str(season_end_year) / "games" / f"{game['id']}.json"
    if not path.exists():
        continue
    summary = json.loads(path.read_text(encoding="utf-8"))
    players, expected = extract_boxscore(summary)
    game_attempts = classify_game(game, summary)
    attempts.extend(game_attempts)
    validations.append(validate_game(game["id"], game_attempts, expected))
```

Write CSV with a stable union of field names, aggregate and write trips, and emit:

```python
manifest = {
    "schema_version": "1.0",
    "season": f"{season_end_year - 1}-{str(season_end_year)[-2:]}",
    "games_requested": len(games),
    "games_downloaded": len(games) - len(download_failures),
    "games_reconciled": sum(item["passed"] for item in validations),
    "download_failures": download_failures,
    "reconciliation_mismatches": [item for item in validations if not item["passed"]],
    "classification_anomalies": sum(bool(row["anomaly"]) for row in attempts),
    "attempts": len(attempts),
    "makes": sum(bool(row["made"]) for row in attempts),
    "players_with_attempts": len({row["player_id"] for row in attempts}),
    "teams_with_attempts": len({row["team_id"] for row in attempts}),
    "complete": not download_failures and all(item["passed"] for item in validations) and not any(row["anomaly"] for row in attempts),
}
```

- [ ] **Step 4: Add the CLI**

```python
import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from nba_ft_lab.ledger import build_ledger


def main() -> int:
    parser = argparse.ArgumentParser(description="Build and reconcile the NBA free throw attempt ledger.")
    parser.add_argument("--season-end-year", type=int, required=True)
    parser.add_argument("--root", type=Path, default=PROJECT_ROOT)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    result = build_ledger(args.root.resolve(), args.season_end_year, args.workers, args.limit)
    print(json.dumps(result, indent=2))
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 5: Run local verification**

Run: `python -m unittest discover -s tests -v`

Expected: all tests pass.

Run: `python -m compileall -q src scripts`

Expected: exit code zero with no output.

- [ ] **Step 6: Commit the builder**

```powershell
git add -- src/nba_ft_lab/ledger.py scripts/build_ledger.py tests/test_ledger.py README.md
git commit -m "feat: build resumable league free throw ledger"
```

### Task 6: Sample audit and complete-season run

**Files:**
- Generated, ignored: `raw/espn/2026/games/*.json`
- Generated, ignored: `data/free_throw_attempts.csv`
- Generated, ignored: `data/free_throw_trips.csv`
- Generated, ignored: `data/game-validations.json`
- Generated, ignored: `data/ledger-manifest.json`
- Modify only after verified run: `index.html`

**Interfaces:**
- Consumes the discovery inventory created by `scripts/download_season.py`.
- Produces an audited local ledger and live build-status metrics.

- [ ] **Step 1: Rebuild the season inventory in the standalone repository**

Run: `python scripts/download_season.py --season-end-year 2026`

Expected: 30 teams, 1,326 schedule records, 1,322 completed games, four non-completed records, and zero failures.

- [ ] **Step 2: Run and inspect a three-game sample**

Run: `python scripts/build_ledger.py --season-end-year 2026 --workers 3 --limit 3`

Expected: three games downloaded. Inspect `data/ledger-manifest.json`, every mismatch, and every anomaly before expanding scope.

- [ ] **Step 3: Convert general source exceptions into fixtures**

For each mismatch or anomaly, capture the smallest relevant play/box-score fragment in the appropriate existing test file, watch the regression test fail, fix the general parsing rule, and rerun the three-game sample. Do not add player-specific exceptions.

- [ ] **Step 4: Run the complete season**

Run: `python scripts/build_ledger.py --season-end-year 2026 --workers 6`

Expected release gate: `games_requested: 1322`, `games_downloaded: 1322`, `games_reconciled: 1322`, zero download failures, zero reconciliation mismatches, zero classification anomalies, and `complete: true`.

- [ ] **Step 5: Verify cache reuse and outputs**

Run the same command again. Expected: no game summary cache files are rewritten, output counts remain identical, and completion stays true.

Run: `python -m unittest discover -s tests -v`

Expected: all tests pass.

- [ ] **Step 6: Update and publish verified status**

Update `index.html` only with counts read from `data/ledger-manifest.json`, keep the dashboard labeled as the following phase, add or update a status-page assertion, commit, push the feature branch, merge to `main`, and confirm the Pages build and public HTTP 200 response.

## Completion Gate

This phase is complete only when all 1,322 completed games are cached and every player/team FTA total reconciles. If the full run reveals source-specific ambiguity, retain the evidence, add a general regression fixture, and keep `complete: false` until resolved. Workload stints, aggregates, narrative findings, and the final standalone dashboard remain the next planned phase.
