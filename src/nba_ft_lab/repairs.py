from collections import Counter


def apply_source_overrides(
    attempts: list[dict], overrides: list[dict]
) -> tuple[list[dict], list[dict]]:
    rows = [dict(row) for row in attempts]
    repairs = []
    by_trip = {
        (str(item["game_id"]), str(item["trip_id"])): item for item in overrides
    }
    for row in rows:
        override = by_trip.get((str(row.get("game_id", "")), str(row["trip_id"])))
        if not override:
            continue
        original_id = str(row["player_id"])
        row["source_player_id"] = original_id
        row["player_id"] = str(override["player_id"])
        row["player_name"] = override["player_name"]
        row["shooter_corrected"] = True
        row["source_repair"] = "official source override"
        row["repair_evidence"] = override["source_url"]
        repairs.append(
            {
                "attempt_id": row.get("attempt_id", ""),
                "team_id": str(row["team_id"]),
                "source_player_id": original_id,
                "player_id": str(override["player_id"]),
                "repair": "official source override",
                "source_url": override["source_url"],
            }
        )
    return rows, repairs


def _observed_totals(attempts: list[dict]):
    attempt_counts = Counter(
        (str(row["team_id"]), str(row["player_id"])) for row in attempts
    )
    make_counts = Counter(
        (str(row["team_id"]), str(row["player_id"]))
        for row in attempts
        if row.get("made")
    )
    return attempt_counts, make_counts


def repair_shooter_attributions(
    attempts: list[dict],
    official_player_totals: dict[tuple[str, str], dict[str, int]],
) -> tuple[list[dict], list[dict]]:
    rows = [dict(row) for row in attempts]
    repairs = []
    names = {
        (str(row["team_id"]), str(row["player_id"])): row.get("player_name", "")
        for row in rows
    }

    actual_attempts, _ = _observed_totals(rows)
    for row in rows:
        team_id = str(row["team_id"])
        source_key = (team_id, str(row["player_id"]))
        candidate_id = str(row.get("attribution_candidate_player_id", ""))
        candidate_key = (team_id, candidate_id)
        if not candidate_id or candidate_key == source_key:
            continue
        source_official = official_player_totals.get(
            source_key, {"attempts": 0, "makes": 0}
        )
        candidate_official = official_player_totals.get(
            candidate_key, {"attempts": 0, "makes": 0}
        )
        if (
            actual_attempts[source_key] <= source_official["attempts"]
            or actual_attempts[candidate_key] >= candidate_official["attempts"]
        ):
            continue
        original_id = str(row["player_id"])
        row["source_player_id"] = original_id
        row["player_id"] = candidate_id
        row["player_name"] = row.get("attribution_candidate_player_name", "")
        row["shooter_corrected"] = True
        row["source_repair"] = "shooter attribution corrected"
        row["repair_evidence"] = (
            "made-shot scorer plus official player FTA reconciliation"
        )
        actual_attempts[source_key] -= 1
        actual_attempts[candidate_key] += 1
        repairs.append(
            {
                "attempt_id": row.get("attempt_id", ""),
                "team_id": team_id,
                "source_player_id": original_id,
                "player_id": candidate_id,
                "repair": "shooter attribution corrected",
            }
        )

    actual_attempts, actual_makes = _observed_totals(rows)
    teams = {team_id for team_id, _ in set(actual_attempts) | set(official_player_totals)}
    for team_id in teams:
        keys = {
            key
            for key in set(actual_attempts) | set(official_player_totals)
            if key[0] == team_id
        }
        over = [
            key
            for key in keys
            if actual_attempts[key]
            > official_player_totals.get(key, {"attempts": 0})["attempts"]
        ]
        under = [
            key
            for key in keys
            if actual_attempts[key]
            < official_player_totals.get(key, {"attempts": 0})["attempts"]
        ]
        if len(over) != 1 or len(under) != 1:
            continue
        source_key, target_key = over[0], under[0]
        target_official = official_player_totals[target_key]
        attempt_delta = target_official["attempts"] - actual_attempts[target_key]
        make_delta = target_official["makes"] - actual_makes[target_key]
        source_official = official_player_totals.get(
            source_key, {"attempts": 0, "makes": 0}
        )
        if (
            actual_attempts[source_key] - source_official["attempts"] != attempt_delta
            or actual_makes[source_key] - source_official["makes"] != make_delta
        ):
            continue

        trips = {}
        for row in rows:
            if (str(row["team_id"]), str(row["player_id"])) == source_key:
                trips.setdefault(row["trip_id"], []).append(row)
        candidates = [
            values
            for values in trips.values()
            if len(values) == attempt_delta
            and sum(bool(row.get("made")) for row in values) == make_delta
        ]
        if len(candidates) != 1:
            continue
        for row in candidates[0]:
            original_id = str(row["player_id"])
            row["source_player_id"] = original_id
            row["player_id"] = target_key[1]
            row["player_name"] = names.get(target_key, target_key[1])
            row["shooter_corrected"] = True
            row["source_repair"] = "shooter attribution corrected"
            row["repair_evidence"] = (
                "unique whole-trip match to official player FTM-FTA"
            )
            repairs.append(
                {
                    "attempt_id": row.get("attempt_id", ""),
                    "team_id": team_id,
                    "source_player_id": original_id,
                    "player_id": target_key[1],
                    "repair": "shooter attribution corrected",
                }
            )
    return rows, repairs


def repair_missing_first_attempts(
    attempts: list[dict],
    official_player_totals: dict[tuple[str, str], dict[str, int]],
) -> tuple[list[dict], list[dict]]:
    observed_attempts = Counter(
        (str(row["team_id"]), str(row["player_id"])) for row in attempts
    )
    observed_makes = Counter(
        (str(row["team_id"]), str(row["player_id"]))
        for row in attempts
        if row.get("made")
    )
    trip_positions = {}
    for row in attempts:
        trip_positions.setdefault(row["trip_id"], set()).add(row["attempt_number"])

    candidates = {}
    for row in attempts:
        key = (str(row["team_id"]), str(row["player_id"]))
        if (
            row.get("attempt_number") == 2
            and row.get("trip_length") == 2
            and 1 not in trip_positions[row["trip_id"]]
        ):
            candidates.setdefault(key, []).append(row)

    inferred_by_attempt_id = {}
    repairs = []
    for key, values in candidates.items():
        official = official_player_totals.get(key)
        if not official or len(values) != 1:
            continue
        attempt_delta = official["attempts"] - observed_attempts[key]
        make_delta = official["makes"] - observed_makes[key]
        if attempt_delta != 1 or make_delta not in (0, 1):
            continue

        second = values[0]
        inferred = dict(second)
        inferred_made = bool(make_delta)
        inferred["attempt_id"] = f'{second["attempt_id"]}-inferred-first'
        inferred["event_id"] = ""
        inferred["event_index"] = int(second.get("event_index", 0)) - 1
        inferred["source_event_index"] = int(second.get("event_index", 0))
        inferred["source_sequence"] = ""
        inferred["made"] = inferred_made
        inferred["attempt_number"] = 1
        inferred["position"] = "1 of 2"
        inferred["previous_result"] = ""
        inferred["description"] = "[inferred] missing free throw 1 of 2"
        inferred["confidence"] = "inferred"
        inferred["anomaly"] = ""
        inferred["source_repair"] = "missing first attempt inferred"
        inferred["repair_evidence"] = (
            "official player FTM-FTA plus observed free throw 2 of 2"
        )

        if inferred_made:
            score_field = (
                "home_score_before" if second.get("venue") == "home" else "away_score_before"
            )
            inferred[score_field] = int(second.get(score_field, 0)) - 1
        home = int(inferred.get("home_score_before", 0))
        away = int(inferred.get("away_score_before", 0))
        margin = home - away if second.get("venue") == "home" else away - home
        inferred["score_margin_before"] = margin
        inferred["score_state"] = (
            "tied" if margin == 0 else "leading" if margin > 0 else "trailing"
        )
        inferred["clutch"] = (
            int(inferred.get("period", 0)) >= 4
            and abs(margin) <= 5
            and inferred.get("clutch", False)
        )

        second["previous_result"] = "made" if inferred_made else "missed"
        inferred_by_attempt_id[second["attempt_id"]] = inferred
        repairs.append(
            {
                "team_id": key[0],
                "player_id": key[1],
                "trip_id": second["trip_id"],
                "repair": "missing first attempt inferred",
                "inferred_result": "made" if inferred_made else "missed",
            }
        )

    repaired_rows = []
    for row in attempts:
        inferred = inferred_by_attempt_id.get(row["attempt_id"])
        if inferred:
            repaired_rows.append(inferred)
        repaired_rows.append(row)
    return repaired_rows, repairs
