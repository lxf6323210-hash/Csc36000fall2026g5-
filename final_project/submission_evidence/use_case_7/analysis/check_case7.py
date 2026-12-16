"""Check saved use case 7 runs against the case requirements.

Reads only files the lab saved (observations.jsonl, events.jsonl, config.json,
state.sqlite3). Pass run folders or matrix folders; a matrix folder is expanded
to its child runs.

  python check_case7.py RUN_OR_MATRIX [RUN_OR_MATRIX ...]
"""
import json
import math
import sqlite3
import sys
from collections import Counter
from pathlib import Path

BUDGET = 3.0
FRESH_SHARE = 0.25
WITHDRAWAL_DEADLINE = 30.0
WITHDRAWAL = "policy:3"
CATALOG_KEY = "alpha:policy-catalog"


def rows(run, name):
    with open(run / f"{name}.jsonl", encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]


def is_fresh(row):
    return (row["status"] == "completed" and row.get("write_acknowledged") is True
            and row["finished"] - row["arrived"] <= BUDGET + 1e-6)


def catalog_entry(run, reader):
    db = sqlite3.connect(f"file:{run / 'state.sqlite3'}?mode=ro&immutable=1", uri=True)
    try:
        found = db.execute("select value from state where reader = ? and state_key = ?",
                           (reader, CATALOG_KEY)).fetchone()
    finally:
        db.close()
    return json.loads(found[0]) if found else None


def check(run):
    config = json.loads((run / "config.json").read_text(encoding="utf-8"))
    observations = rows(run, "observations")
    faults = config.get("faults") or []

    departments = {}
    for tenant in ("alpha", "beta"):
        mine = [row for row in observations if row["tenant"] == tenant]
        fresh = sum(is_fresh(row) for row in mine)
        departments[tenant] = {
            "offered": len(mine),
            "fresh": fresh,
            "needed": len(mine) if not faults else math.ceil(FRESH_SHARE * len(mine)),
            "statuses": dict(Counter(row["status"] for row in mine)),
        }

    pending = sum(row["status"] == "pending" for row in observations)
    slowest = max((row["finished"] - row["arrived"] for row in observations if "finished" in row), default=0.0)
    late = sum(row["finished"] - row["arrived"] > BUDGET + 1e-6 for row in observations if "finished" in row)
    completed_unacked = sum(row["status"] == "completed" and row.get("write_acknowledged") is not True
                            for row in observations)

    processed = [event["time"] for event in rows(run, "events")
                 if event.get("event") == "event_processed" and event.get("reader") == "knowledge"
                 and event.get("request") == WITHDRAWAL]
    withdrawn_at = min(processed) if processed else None
    live = catalog_entry(run, "knowledge")
    replayed = config.get("replay")
    rebuilt = catalog_entry(run, "replay-memory") if replayed else None

    timing_ok = pending == 0 and late == 0
    service_ok = all(d["fresh"] >= d["needed"] for d in departments.values())
    withdrawal_ok = withdrawn_at is not None and withdrawn_at <= WITHDRAWAL_DEADLINE
    live_ok = bool(live and live.get("deleted"))
    return {
        "run": run.name,
        "faults": [f"{f['name']}@{f['at']:g}s" for f in faults],
        "alpha": departments["alpha"],
        "beta": departments["beta"],
        "pending": pending,
        "slowest_s": round(slowest, 3),
        "over_3s": late,
        "completed_without_ack": completed_unacked,
        "withdrawal_processed_s": withdrawn_at,
        "live_view_deleted": live_ok,
        "rebuilt_view_deleted": bool(rebuilt and rebuilt.get("deleted")) if replayed else None,
        "verdict": {
            "every_reply_within_3s": timing_ok,
            "department_fresh_target": service_ok,
            "withdrawal_by_30s": withdrawal_ok,
            "live_view_keeps_deletion": live_ok,
        },
    }


def runs(paths):
    for path in map(Path, paths):
        if (path / "matrix.json").exists():
            yield from sorted(child for child in path.iterdir() if (child / "config.json").exists())
        else:
            yield path


if __name__ == "__main__":
    for run in runs(sys.argv[1:]):
        print(json.dumps(check(run)))
