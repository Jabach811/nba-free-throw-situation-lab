import re

from nba_ft_lab.boxscore import extract_boxscore, extract_team_context
from nba_ft_lab.play_utils import (
    classify_trip_type,
    clock_seconds_remaining,
    parse_timestamp,
    play_text,
)


FT_RE = re.compile(r"(\d+)\s+of\s+(\d+)", re.IGNORECASE)


def _interruption_labels(plays: list[dict]) -> list[str]:
    labels = []
    for play in plays:
        text = play_text(play).lower()
        if "timeout" in text:
            labels.append("timeout")
        if "review" in text or "challenge" in text:
            labels.append("review/challenge")
        if "substitution" in text or "enters the game" in text:
            labels.append("substitution")
    return list(dict.fromkeys(labels))


def classify_game(game: dict, summary: dict) -> list[dict]:
    game_id = str(game["id"])
    plays = summary.get("plays", [])
    players, _ = extract_boxscore(summary)
    context = extract_team_context(summary)
    states = {}
    rows = []

    for event_index, play in enumerate(plays):
        combined = play_text(play)
        if "free throw" not in combined.lower():
            continue

        team_id = str(play.get("team", {}).get("id"))
        participant_ids = [
            str(item.get("athlete", {}).get("id"))
            for item in play.get("participants", [])
        ]
        player_id = next(
            (pid for pid in participant_ids if (team_id, pid) in players),
            participant_ids[0] if participant_ids else "",
        )
        if not player_id or team_id not in context:
            continue

        match = FT_RE.search(combined)
        number, length = map(int, match.groups()) if match else (1, 1)
        key = (team_id, player_id)
        prior = plays[max(0, event_index - 12):event_index]

        if number == 1 or key not in states:
            foul_positions = [
                index
                for index, prior_play in enumerate(prior)
                if "foul" in play_text(prior_play).lower()
            ]
            initial_window = (
                prior[foul_positions[-1] + 1:]
                if foul_positions
                else []
            )
            trip_type, evidence = classify_trip_type(prior, length, combined)
            states[key] = {
                "trip_id": f"{game_id}-{play.get('id', event_index)}",
                "trip_type": trip_type,
                "evidence": evidence,
                "previous": "",
                "previous_time": None,
                "last_event_index": None,
                "initial_window": initial_window,
            }

        state = states[key]
        if state["last_event_index"] is None:
            interruption_window = state["initial_window"]
        else:
            interruption_window = plays[state["last_event_index"] + 1:event_index]
        interruptions = _interruption_labels(interruption_window)

        description = play.get("text", "")
        made = "miss" not in description.lower()
        team_context = context[team_id]
        away_after = int(play.get("awayScore", 0))
        home_after = int(play.get("homeScore", 0))
        away_before = away_after - (
            1 if made and team_context["venue"] == "away" else 0
        )
        home_before = home_after - (
            1 if made and team_context["venue"] == "home" else 0
        )
        margin = (
            home_before - away_before
            if team_context["venue"] == "home"
            else away_before - home_before
        )
        period = int(play.get("period", {}).get("number", 0))
        clock = play.get("clock", {}).get("displayValue", "")
        wallclock = parse_timestamp(play.get("wallclock"))
        explicit_technical = "technical free throw" in combined.lower()
        anomaly = "" if match or explicit_technical else "missing sequence label"
        confidence = "high" if match or explicit_technical else "medium"

        rows.append(
            {
                "attempt_id": f"{game_id}-{event_index}",
                "trip_id": state["trip_id"],
                "game_id": game_id,
                "date": game.get("date", "")[:10],
                "phase": game.get("phase", ""),
                "team_id": team_id,
                "team": team_context["abbreviation"],
                "opponent_id": team_context["opponent_id"],
                "opponent": team_context["opponent"],
                "venue": team_context["venue"],
                "player_id": player_id,
                "player_name": players.get((team_id, player_id), player_id),
                "event_id": play.get("id", ""),
                "event_index": event_index,
                "source_sequence": play.get("sequenceNumber", ""),
                "period": period,
                "period_label": (
                    f"Q{period}" if period <= 4 else f"OT{period - 4}"
                ),
                "clock": clock,
                "wallclock": play.get("wallclock", ""),
                "made": made,
                "attempt_number": number,
                "trip_length": length,
                "position": f"{number} of {length}",
                "previous_result": state["previous"],
                "trip_type": state["trip_type"],
                "trip_type_evidence": state["evidence"],
                "interruptions": ";".join(interruptions),
                "timeout_before": "timeout" in interruptions,
                "review_before": "review/challenge" in interruptions,
                "substitution_before": "substitution" in interruptions,
                "interrupted": bool(interruptions),
                "seconds_since_previous_ft": (
                    int((wallclock - state["previous_time"]).total_seconds())
                    if wallclock and state["previous_time"]
                    else ""
                ),
                "away_score_before": away_before,
                "home_score_before": home_before,
                "score_margin_before": margin,
                "score_state": (
                    "tied" if margin == 0 else "leading" if margin > 0 else "trailing"
                ),
                "clutch": (
                    period >= 4
                    and clock_seconds_remaining(clock) <= 300
                    and abs(margin) <= 5
                ),
                "description": description,
                "confidence": confidence,
                "anomaly": anomaly,
            }
        )

        state["previous"] = "made" if made else "missed"
        state["previous_time"] = wallclock
        state["last_event_index"] = event_index

    return rows
