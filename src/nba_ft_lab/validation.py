from collections import Counter


def validate_game(
    game_id: str,
    attempts: list[dict],
    expected: dict[tuple[str, str], int],
) -> dict:
    actual_by_player = Counter(
        (str(row["team_id"]), str(row["player_id"])) for row in attempts
    )
    player_keys = set(actual_by_player) | {
        (str(team_id), str(player_id))
        for (team_id, player_id), value in expected.items()
        if value
    }
    player_mismatches = []
    for team_id, player_id in sorted(player_keys):
        actual_value = actual_by_player.get((team_id, player_id), 0)
        expected_value = expected.get((team_id, player_id), 0)
        if actual_value != expected_value:
            player_mismatches.append(
                {
                    "team_id": team_id,
                    "player_id": player_id,
                    "actual": actual_value,
                    "expected": expected_value,
                }
            )

    actual_by_team = Counter()
    expected_by_team = Counter()
    for (team_id, _), value in actual_by_player.items():
        actual_by_team[team_id] += value
    for (team_id, _), value in expected.items():
        expected_by_team[str(team_id)] += value

    team_mismatches = []
    for team_id in sorted(set(actual_by_team) | set(expected_by_team)):
        actual_value = actual_by_team.get(team_id, 0)
        expected_value = expected_by_team.get(team_id, 0)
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
        "expected": sum(expected.values()),
        "player_mismatches": player_mismatches,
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
