from collections import defaultdict

from nba_ft_lab.analysis import summarize_attempts


def build_dashboard_data(
    attempts: list[dict], teams: list[dict], manifest: dict
) -> dict:
    team_meta = {str(team["id"]): team for team in teams}
    by_team = defaultdict(list)
    by_team_player = defaultdict(list)
    player_names = {}
    for row in attempts:
        team_id = str(row["team_id"])
        player_id = str(row["player_id"])
        by_team[team_id].append(row)
        by_team_player[(team_id, player_id)].append(row)
        player_names[(team_id, player_id)] = row.get("player_name", player_id)

    team_records = []
    for team_id, rows in by_team.items():
        meta = team_meta.get(
            team_id,
            {"id": team_id, "name": rows[0].get("team", team_id), "abbreviation": rows[0].get("team", team_id)},
        )
        players = []
        for (player_team_id, player_id), player_rows in by_team_player.items():
            if player_team_id != team_id:
                continue
            players.append(
                {
                    "id": player_id,
                    "name": player_names[(team_id, player_id)],
                    "summary": summarize_attempts(player_rows),
                }
            )
        players.sort(key=lambda item: item["name"])
        team_records.append(
            {
                "id": team_id,
                "name": meta.get("name", meta.get("displayName", team_id)),
                "abbreviation": meta.get("abbreviation", ""),
                "summary": summarize_attempts(rows),
                "players": players,
            }
        )
    team_records.sort(key=lambda item: item["name"])

    return {
        "meta": {
            "schema_version": "1.0",
            "season": manifest.get("season", ""),
            "games": manifest.get("games_reconciled", 0),
            "attempts": len(attempts),
            "players": len({str(row["player_id"]) for row in attempts}),
            "teams": len(team_records),
            "source_repairs": len(manifest.get("source_repairs", [])),
            "player_boxscore_gaps": len(manifest.get("player_boxscore_gaps", [])),
            "floor_time_unresolved": manifest.get("floor_time_unresolved", 0),
        },
        "league": summarize_attempts(attempts),
        "teams": team_records,
    }
