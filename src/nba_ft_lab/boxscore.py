def extract_boxscore(summary: dict):
    players = {}
    expected = {}
    for block in summary.get("boxscore", {}).get("players", []):
        team_id = str(block.get("team", {}).get("id"))
        for group in block.get("statistics", []):
            keys = group.get("keys", [])
            ft_index = (
                keys.index("freeThrowsMade-freeThrowsAttempted")
                if "freeThrowsMade-freeThrowsAttempted" in keys
                else None
            )
            for entry in group.get("athletes", []):
                athlete = entry.get("athlete", {})
                player_id = str(athlete.get("id"))
                players[(team_id, player_id)] = athlete.get(
                    "displayName",
                    athlete.get("shortName", player_id),
                )
                if ft_index is not None and len(entry.get("stats", [])) > ft_index:
                    value = entry["stats"][ft_index]
                    expected[(team_id, player_id)] = (
                        int(value.rsplit("-", 1)[-1]) if "-" in value else 0
                    )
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
