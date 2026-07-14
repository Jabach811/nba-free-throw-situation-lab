from collections import defaultdict


DIMENSIONS = {
    "phase": "phase",
    "trip_type": "trip_type",
    "position": "position",
    "previous_result": "previous_result",
    "interruption_state": "interrupted",
    "period": "period_label",
    "clutch": "clutch",
    "score_state": "score_state",
    "total_minutes": "total_minutes_bin",
    "stint_minutes": "stint_minutes_bin",
    "venue": "venue",
}


def _metrics(rows: list[dict]) -> dict:
    attempts = len(rows)
    makes = sum(bool(row.get("made")) for row in rows)
    return {
        "attempts": attempts,
        "makes": makes,
        "misses": attempts - makes,
        "pct": round(100 * makes / attempts, 1) if attempts else None,
    }


def _label(dimension: str, value) -> str:
    if dimension == "interruption_state":
        return "Interrupted" if value else "Uninterrupted"
    if dimension == "clutch":
        return "Clutch" if value else "Non-clutch"
    if value in (None, ""):
        return "No prior attempt" if dimension == "previous_result" else "Unknown"
    return str(value)


def _breakdown(rows: list[dict], dimension: str, field: str) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        groups[_label(dimension, row.get(field))].append(row)
    values = [{"label": label, **_metrics(group)} for label, group in groups.items()]
    return sorted(values, key=lambda item: (-item["attempts"], item["label"]))


def _interruption_types(rows: list[dict]) -> list[dict]:
    groups = defaultdict(list)
    for row in rows:
        labels = [label for label in str(row.get("interruptions", "")).split(";") if label]
        for label in labels:
            groups[label].append(row)
    values = [{"label": label, **_metrics(group)} for label, group in groups.items()]
    return sorted(values, key=lambda item: (-item["attempts"], item["label"]))


def _analysis(overall: dict, breakdowns: dict[str, list[dict]]) -> list[str]:
    attempts = overall["attempts"]
    findings = [
        f'{overall["makes"]} makes in {attempts} attempts ({overall["pct"]:.1f}%).'
    ]
    if attempts < 10:
        findings.append("The sample is small, so situational splits are descriptive only.")
        return findings

    minimum = max(3, min(10, attempts // 10))
    trip_values = [
        item for item in breakdowns["trip_type"] if item["attempts"] >= minimum
    ]
    if len(trip_values) >= 2:
        best = max(trip_values, key=lambda item: item["pct"])
        worst = min(trip_values, key=lambda item: item["pct"])
        findings.append(
            f'Best qualifying trip type: {best["label"]} at {best["pct"]:.1f}% '
            f'({best["attempts"]} attempts); lowest: {worst["label"]} at '
            f'{worst["pct"]:.1f}% ({worst["attempts"]}).'
        )

    interruption = {item["label"]: item for item in breakdowns["interruption_state"]}
    interrupted = interruption.get("Interrupted")
    clean = interruption.get("Uninterrupted")
    if interrupted and clean and min(interrupted["attempts"], clean["attempts"]) >= minimum:
        delta = interrupted["pct"] - clean["pct"]
        direction = "higher" if delta >= 0 else "lower"
        findings.append(
            f'Interrupted attempts were {abs(delta):.1f} points {direction} than '
            f'uninterrupted attempts ({interrupted["attempts"]} vs {clean["attempts"]} attempts).'
        )

    prior = {
        item["label"]: item
        for item in breakdowns["previous_result"]
        if item["label"] in ("made", "missed")
    }
    if set(prior) == {"made", "missed"} and min(
        prior["made"]["attempts"], prior["missed"]["attempts"]
    ) >= minimum:
        findings.append(
            f'After a made prior free throw: {prior["made"]["pct"]:.1f}%; after a miss: '
            f'{prior["missed"]["pct"]:.1f}%.'
        )

    floor_values = [
        item
        for item in breakdowns["total_minutes"]
        if item["label"] != "unknown" and item["attempts"] >= minimum
    ]
    if len(floor_values) >= 2:
        best = max(floor_values, key=lambda item: item["pct"])
        worst = min(floor_values, key=lambda item: item["pct"])
        findings.append(
            f'Total-floor-time range was strongest at {best["label"]} minutes '
            f'({best["pct"]:.1f}%) and weakest at {worst["label"]} ({worst["pct"]:.1f}%).'
        )
    return findings


def summarize_attempts(rows: list[dict]) -> dict:
    overall = _metrics(rows)
    breakdowns = {
        dimension: _breakdown(rows, dimension, field)
        for dimension, field in DIMENSIONS.items()
    }
    breakdowns["interruption_type"] = _interruption_types(rows)
    return {
        "overall": overall,
        "breakdowns": breakdowns,
        "analysis": _analysis(overall, breakdowns),
    }
