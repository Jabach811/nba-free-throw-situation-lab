from nba_ft_lab.models import Game, Team


PHASES = {2: "Regular Season", 3: "Playoffs", 5: "Play-In"}
TEAM_DIRECTORY_URL = (
    "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams?limit=100"
)


def schedule_url(team_abbreviation: str, season_end_year: int, phase_id: int) -> str:
    return (
        "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/"
        f"{team_abbreviation.lower()}/schedule?season={season_end_year}&seasontype={phase_id}"
    )


def parse_teams(payload: dict) -> list[Team]:
    entries = (
        payload.get("sports", [{}])[0]
        .get("leagues", [{}])[0]
        .get("teams", [])
    )
    teams = []
    for entry in entries:
        team = entry.get("team", entry)
        teams.append(
            Team(
                id=str(team["id"]),
                slug=team["slug"],
                abbreviation=team["abbreviation"],
                name=team["displayName"],
            )
        )
    return sorted(teams, key=lambda team: team.name)


def parse_schedule(payload: dict, requested_phase_id: int) -> list[Game]:
    if requested_phase_id not in PHASES:
        raise ValueError(f"Unsupported phase ID: {requested_phase_id}")

    games = []
    for event in payload.get("events", []):
        season_type = event.get("seasonType", {})
        phase_id = int(season_type.get("type", season_type.get("id", 0)))
        if phase_id != requested_phase_id:
            continue
        competitions = event.get("competitions", [])
        status = (
            competitions[0].get("status", {})
            if competitions
            else event.get("status", {})
        )
        games.append(
            Game(
                id=str(event["id"]),
                date=event.get("date", ""),
                phase_id=phase_id,
                phase=PHASES[phase_id],
                completed=bool(status.get("type", {}).get("completed", False)),
            )
        )
    return games
