from collections import Counter

from nba_ft_lab.play_utils import clock_seconds_remaining


def _game_elapsed_seconds(period: int, clock: str) -> int:
    if period <= 4:
        return (period - 1) * 720 + (720 - clock_seconds_remaining(clock))
    return 2880 + (period - 5) * 300 + (300 - clock_seconds_remaining(clock))


def _ten_minute_bin(seconds: int | str) -> str:
    if seconds == "":
        return "unknown"
    minutes = int(seconds) // 60
    if minutes >= 40:
        return "40+"
    lower = (minutes // 10) * 10
    return f"{lower}-{lower + 10}"


def _starters(summary: dict) -> set[tuple[str, str]]:
    result = set()
    for block in summary.get("boxscore", {}).get("players", []):
        team_id = str(block.get("team", {}).get("id"))
        for group in block.get("statistics", []):
            for entry in group.get("athletes", []):
                if entry.get("starter"):
                    result.add((team_id, str(entry.get("athlete", {}).get("id"))))
    return result


def attach_floor_time(attempts: list[dict], summary: dict) -> list[dict]:
    rows = [dict(row) for row in attempts]
    by_event = {}
    for row in rows:
        event_index = int(row.get("source_event_index", row.get("event_index", 0)))
        by_event.setdefault(event_index, []).append(row)

    on_court = _starters(summary)
    entered_at = {key: 0 for key in on_court}
    accumulated = Counter()

    for event_index, play in enumerate(summary.get("plays", [])):
        period = int(play.get("period", {}).get("number", 0))
        clock = play.get("clock", {}).get("displayValue", "")
        if not period or not clock:
            continue
        elapsed = _game_elapsed_seconds(period, clock)

        for row in by_event.get(event_index, []):
            key = (str(row["team_id"]), str(row["player_id"]))
            if key in on_court:
                stint = max(0, elapsed - entered_at[key])
                total = accumulated[key] + stint
                confidence = "high"
            else:
                stint = ""
                total = accumulated[key]
                confidence = "unresolved"
            row["total_floor_seconds_before"] = total
            row["total_minutes_before"] = round(total / 60, 2)
            row["stint_seconds_before"] = stint
            row["stint_minutes_before"] = (
                round(stint / 60, 2) if stint != "" else ""
            )
            row["total_minutes_bin"] = _ten_minute_bin(total)
            row["stint_minutes_bin"] = _ten_minute_bin(stint)
            row["floor_time_confidence"] = confidence

        if "enters the game for" not in play.get("text", "").lower():
            continue
        participants = play.get("participants", [])
        if len(participants) < 2:
            continue
        team_id = str(play.get("team", {}).get("id"))
        entrant = (team_id, str(participants[0].get("athlete", {}).get("id")))
        exiting = (team_id, str(participants[1].get("athlete", {}).get("id")))
        if exiting in on_court:
            accumulated[exiting] += max(0, elapsed - entered_at[exiting])
            on_court.remove(exiting)
        on_court.add(entrant)
        entered_at[entrant] = elapsed

    for row in rows:
        if "total_floor_seconds_before" not in row:
            row["total_floor_seconds_before"] = ""
            row["total_minutes_before"] = ""
            row["stint_seconds_before"] = ""
            row["stint_minutes_before"] = ""
            row["total_minutes_bin"] = "unknown"
            row["stint_minutes_bin"] = "unknown"
            row["floor_time_confidence"] = "unresolved"
    return rows
