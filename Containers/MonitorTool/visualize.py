"""Timestamp and stage-summary helpers for the web view."""

import re
from datetime import datetime, timezone

# Convert stored timestanps into timezone datetimes #
def parse_time(value):
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    # Status timestamps #
    value = re.sub(r"(\.\d{6})\d+", r"\1", value)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))

# Format seconds in mm:ss #
def minutes_seconds(seconds):
    seconds = max(0, round(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"

# build summary rows from stages #
def stage_rows(events, samples):
    final_counts = {}
    found_candidates = None
    for event in events:
        message = event.get("message", "")
        match = re.fullmatch(r"db contains (\d+) (files|chunks|candidates|clones)", message)
        if match:
            final_counts[match.group(2)] = int(match.group(1))
        match = re.fullmatch(r"Found (\d+) candidates", message)
        if match:
            found_candidates = int(match.group(1))
    units = {"fileStorage": "files", "chunking": "chunks",
             "candidateIdentification": "candidates", "cloneExpansion": "clones"}
    rows = []
    for index, event in enumerate(events):
        if event.get("event") != "stage_started":
            continue
        stage = event.get("stage", "?")
        start = parse_time(event["timestamp"])
        end = None
        for following in events[index + 1:]:
            kind = following.get("event")
            if kind in ("stage_started", "run_completed") or (
                kind == "stage_completed" and following.get("stage") == stage
            ):
                end = parse_time(following["timestamp"])
                break
        unit = units.get(stage)
        count = found_candidates if stage == "candidateIdentification" else final_counts.get(unit)
        if count is None and unit:
            relevant = [s for s in samples if s.get("stage") == stage]
            if relevant:
                count = relevant[-1]["counts"].get(unit)
        elapsed = minutes_seconds((end - start).total_seconds()) if end else "—"
        if stage not in ("clear", "summary"):
            rows.append({"stage": stage, "unit": unit, "items": count, "time": elapsed})
    return rows
