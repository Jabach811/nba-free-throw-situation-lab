def _parse_free_throws(value: str) -> dict[str, int]:
    if "-" not in value:
        return {"makes": 0, "attempts": 0}
    makes, attempts = value.rsplit("-", 1)
    return {"makes": int(makes), "attempts": int(attempts)}


def extract_player_free_throw_totals(
    summary: dict,
) -> dict[tuple[str, str], dict[str, int]]:
    totals = {}
    for block in summary.get("boxscore", {}).get("players", []):
        team_id = str(block.get("team", {}).get("id"))
        for group in block.get("statistics", []):
            keys = group.get("keys", [])
            if "freeThrowsMade-freeThrowsAttempted" not in keys:
                continue
            ft_index = keys.index("freeThrowsMade-freeThrowsAttempted")
            for entry in group.get("athletes", []):
                stats = entry.get("stats", [])
                if len(stats) <= ft_index:
                    continue
                player_id = str(entry.get("athlete", {}).get("id"))
                totals[(team_id, player_id)] = _parse_free_throws(stats[ft_index])
    return totals


def extract_team_free_throw_totals(summary: dict) -> dict[str, dict[str, int]]:
    totals = {}
    for block in summary.get("boxscore", {}).get("teams", []):
        team_id = str(block.get("team", {}).get("id"))
        for statistic in block.get("statistics", []):
            if statistic.get("name") == "freeThrowsMade-freeThrowsAttempted":
                totals[team_id] = _parse_free_throws(
                    str(statistic.get("displayValue", ""))
                )
                break
    return totals


def extract_boxscore(summary: dict):
    players = {}
    player_totals = extract_player_free_throw_totals(summary)
    for block in summary.get("boxscore", {}).get("players", []):
        team_id = str(block.get("team", {}).get("id"))
        for group in block.get("statistics", []):
            keys = group.get("keys", [])
            for entry in group.get("athletes", []):
                athlete = entry.get("athlete", {})
                player_id = str(athlete.get("id"))
                players[(team_id, player_id)] = athlete.get(
                    "displayName",
                    athlete.get("shortName", player_id),
                )
    expected = {key: value["attempts"] for key, value in player_totals.items()}
    return players, expected


def extract_team_context(summary: dict) -> dict[str, dict]:
    competitors = (
        summary.get("header", {})
        .get("competitions", [{}])[0]
        .get("competitors", [])
    )
    result = {}
    for competitor in competitors:
        team = competitor.get("team", competitor)
        team_id = str(competitor.get("id", team.get("id")))
        opponent = next(
            item
            for item in competitors
            if str(item.get("id", item.get("team", {}).get("id"))) != team_id
        )
        opponent_team = opponent.get("team", opponent)
        result[team_id] = {
            "team_name": team.get("displayName", ""),
            "abbreviation": team.get("abbreviation", ""),
            "venue": competitor.get("homeAway", ""),
            "opponent_id": str(opponent.get("id", opponent_team.get("id"))),
            "opponent": opponent_team.get("abbreviation", ""),
        }
    return result
