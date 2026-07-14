from datetime import datetime


def clock_seconds_remaining(clock: str) -> float:
    if not clock:
        return 0.0
    if ":" not in clock:
        return float(clock)
    minutes, seconds = clock.split(":", 1)
    return int(minutes) * 60 + float(seconds)


def parse_timestamp(value: str | None):
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def play_text(play: dict) -> str:
    return (
        f"{play.get('type', {}).get('text', '')} {play.get('text', '')}"
    ).strip()


def classify_trip_type(
    prior: list[dict],
    trip_length: int,
    current_text: str,
) -> tuple[str, str]:
    evidence_text = " | ".join(
        [play_text(play) for play in prior] + [current_text]
    ).lower()
    for label, needles in (
        ("technical", ("technical free throw", "technical foul")),
        ("defensive-three-seconds", ("defensive 3", "defensive three")),
        ("transition-take", ("take foul",)),
        ("clear-path", ("clear path",)),
        ("flagrant", ("flagrant",)),
        ("away-from-play", ("away from play",)),
    ):
        needle = next((value for value in needles if value in evidence_text), None)
        if needle:
            return label, needle

    made_shot = any(
        "free throw" not in play_text(play).lower()
        and (
            " makes " in f" {play_text(play).lower()} "
            or "made shot" in play_text(play).lower()
        )
        for play in prior
    )
    if trip_length == 1 and made_shot:
        return "and-one", "one shot after made field goal"
    return "shooting", "structured free throw sequence"
