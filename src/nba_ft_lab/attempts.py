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


def _made_shot_player_id(
    prior: list[dict],
    team_id: str,
    players: dict[tuple[str, str], str],
) -> str:
    foul_index = next(
        (
            index
            for index in range(len(prior) - 1, -1, -1)
            if "foul" in play_text(prior[index]).lower()
        ),
        None,
    )
    if foul_index is None or "shooting foul" not in play_text(prior[foul_index]).lower():
        return ""

    foul_clock = prior[foul_index].get("clock", {}).get("displayValue", "")
    for shot_index in range(foul_index - 1, -1, -1):
        prior_play = prior[shot_index]
        text = play_text(prior_play).lower()
        if not text:
            continue
        if str(prior_play.get("team", {}).get("id")) != team_id:
            return ""
        if " makes " not in f" {text} " and "made shot" not in text:
            return ""
        if prior_play.get("clock", {}).get("displayValue", "") != foul_clock:
            return ""
        for participant in prior_play.get("participants", []):
            player_id = str(participant.get("athlete", {}).get("id"))
            if (team_id, player_id) in players:
                return player_id
        return ""
    return ""


def _duplicate_free_throw_events(plays: list[dict]) -> tuple[set[int], dict[int, str]]:
    latest_by_signature = {}
    skipped = set()
    repaired = {}
    for index, play in enumerate(plays):
        text = play.get("text", "")
        if "free throw" not in text.lower():
            continue
        signature = (
            str(play.get("team", {}).get("id")),
            tuple(
                str(item.get("athlete", {}).get("id"))
                for item in play.get("participants", [])
            ),
            play.get("period", {}).get("number"),
            play.get("clock", {}).get("displayValue"),
            play.get("awayScore"),
            play.get("homeScore"),
            text,
        )
        previous = latest_by_signature.get(signature)
        if previous is not None and index - previous <= 6:
            skipped.add(previous)
            repaired[index] = str(plays[previous].get("id", ""))
        latest_by_signature[signature] = index
    return skipped, repaired


def classify_game(game: dict, summary: dict) -> list[dict]:
    game_id = str(game["id"])
    plays = summary.get("plays", [])
    players, _ = extract_boxscore(summary)
    context = extract_team_context(summary)
    states = {}
    rows = []
    skipped_duplicates, duplicate_repairs = _duplicate_free_throw_events(plays)

    for event_index, play in enumerate(plays):
        if event_index in skipped_duplicates:
            continue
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
        prior = plays[max(0, event_index - 12):event_index]
        source_player_id = player_id
        preliminary_type, preliminary_evidence = classify_trip_type(
            prior, length, combined
        )
        attribution_candidate_player_id = ""
        if number == 1 and preliminary_type == "and-one":
            attribution_candidate_player_id = _made_shot_player_id(
                prior, team_id, players
            )
        key = (team_id, player_id)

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
            states[key] = {
                "trip_id": f"{game_id}-{play.get('id', event_index)}",
                "trip_type": preliminary_type,
                "evidence": preliminary_evidence,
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
                "source_player_id": source_player_id,
                "shooter_corrected": False,
                "attribution_candidate_player_id": attribution_candidate_player_id,
                "attribution_candidate_player_name": players.get(
                    (team_id, attribution_candidate_player_id), ""
                ),
                "source_repair": (
                    "stale duplicate removed" if event_index in duplicate_repairs else ""
                ),
                "removed_source_event_id": duplicate_repairs.get(event_index, ""),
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
