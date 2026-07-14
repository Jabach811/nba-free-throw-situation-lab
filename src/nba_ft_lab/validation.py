from collections import Counter


def validate_game(
    game_id: str,
    attempts: list[dict],
    expected: dict[tuple[str, str], int],
    official_team_totals: dict[str, dict[str, int]] | None = None,
) -> dict:
    actual_by_player = Counter(
        (str(row["team_id"]), str(row["player_id"])) for row in attempts
    )
    player_keys = set(actual_by_player) | {
        (str(team_id), str(player_id))
        for (team_id, player_id), value in expected.items()
        if value
    }
    expected_by_team = Counter()
    for (team_id, _), value in expected.items():
        expected_by_team[str(team_id)] += value

    actual_absent_by_team = Counter()
    for (team_id, player_id), value in actual_by_player.items():
        if (team_id, player_id) not in expected:
            actual_absent_by_team[team_id] += value

    player_boxscore_gaps = []
    gap_teams = set()
    if official_team_totals:
        for team_id, absent_attempts in actual_absent_by_team.items():
            official_attempts = official_team_totals.get(team_id, {}).get("attempts")
            if (
                official_attempts is not None
                and official_attempts - expected_by_team[team_id] == absent_attempts
            ):
                gap_teams.add(team_id)
                for (actual_team_id, player_id), value in actual_by_player.items():
                    if actual_team_id == team_id and (team_id, player_id) not in expected:
                        player_boxscore_gaps.append(
                            {
                                "team_id": team_id,
                                "player_id": player_id,
                                "attempts": value,
                                "evidence": "official team total exceeds player table by observed attempts",
                            }
                        )

    player_mismatches = []
    for team_id, player_id in sorted(player_keys):
        actual_value = actual_by_player.get((team_id, player_id), 0)
        expected_value = expected.get((team_id, player_id), 0)
        is_documented_gap = team_id in gap_teams and (team_id, player_id) not in expected
        if actual_value != expected_value and not is_documented_gap:
            player_mismatches.append(
                {
                    "team_id": team_id,
                    "player_id": player_id,
                    "actual": actual_value,
                    "expected": expected_value,
                }
            )

    actual_by_team = Counter()
    for (team_id, _), value in actual_by_player.items():
        actual_by_team[team_id] += value

    reconciled_expected_by_team = Counter(expected_by_team)
    if official_team_totals:
        reconciled_expected_by_team.update(
            {
                str(team_id): totals["attempts"] - expected_by_team[str(team_id)]
                for team_id, totals in official_team_totals.items()
            }
        )

    team_mismatches = []
    for team_id in sorted(set(actual_by_team) | set(reconciled_expected_by_team)):
        actual_value = actual_by_team.get(team_id, 0)
        expected_value = reconciled_expected_by_team.get(team_id, 0)
        if actual_value != expected_value:
            team_mismatches.append(
                {
                    "team_id": team_id,
                    "actual": actual_value,
                    "expected": expected_value,
                }
            )

    return {
        "game_id": str(game_id),
        "actual": sum(actual_by_player.values()),
        "expected": sum(reconciled_expected_by_team.values()),
        "player_mismatches": player_mismatches,
        "player_boxscore_gaps": player_boxscore_gaps,
        "team_mismatches": team_mismatches,
        "passed": not player_mismatches and not team_mismatches,
    }


def aggregate_trips(attempts: list[dict]) -> list[dict]:
    grouped = {}
    for row in attempts:
        grouped.setdefault(row["trip_id"], []).append(row)

    trips = []
    for trip_id, values in grouped.items():
        values.sort(key=lambda row: int(row.get("event_index", 0)))
        first = values[0]
        interruptions = []
        for row in values:
            interruptions.extend(
                label for label in row.get("interruptions", "").split(";") if label
            )
        trips.append(
            {
                "trip_id": trip_id,
                "game_id": first["game_id"],
                "date": first.get("date", ""),
                "phase": first.get("phase", ""),
                "team_id": first["team_id"],
                "team": first.get("team", ""),
                "opponent": first.get("opponent", ""),
                "venue": first.get("venue", ""),
                "player_id": first["player_id"],
                "player_name": first["player_name"],
                "period": first["period"],
                "clock": first["clock"],
                "trip_type": first["trip_type"],
                "trip_length": first["trip_length"],
                "attempts": len(values),
                "makes": sum(bool(row["made"]) for row in values),
                "result_sequence": "-".join(
                    "M" if row["made"] else "X" for row in values
                ),
                "interruptions": ";".join(dict.fromkeys(interruptions)),
            }
        )
    return sorted(trips, key=lambda row: (row["game_id"], row["trip_id"]))
