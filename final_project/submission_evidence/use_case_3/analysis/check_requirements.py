"""Check case 3 runs against the requirements in use_cases/use_case_3.md.

Usage:
  python3 check_requirements.py PATH [PATH ...]          one JSON line per run
  python3 check_requirements.py --table PATH [PATH ...]  one short row per run

PATH can be a run folder, a matrix folder, or any folder that contains them.
Only three saved files are read per run: config.json, summary.json and
observations.jsonl.

Every submission lands in exactly one bucket:
  fresh      status "completed", write_acknowledged true, elapsed <= 15 s
  explicit   any other status (overloaded, timed-out, ...) within 15 s
  unacked    "completed" within 15 s but the storage write was not acknowledged
  late       finished after 15 s, whatever the status
  pending    never finished

The checks, one per requirement in the case file:
  fresh_target          no fault: every submission fresh; with faults: ceil(0.95 * offered)
  failures_explicit     nothing unacked, late or pending (all non-fresh are explicit failures)
  nothing_pending       no pending submission at the stop time
  acked_labels_kept     every acknowledged label is on all three nodes for its photograph
  all_copies_have_both  n0, n1 and n2 each hold bird and wetland in all four records (12/12)
  no_extra_labels       no copy holds a label other than bird and wetland, or one twice
  archive_once_each     archive enabled; every completed request archived exactly once
"""
import json
import math
import os
import sys
from collections import Counter

LIMIT_SECONDS = 15.0
NODES = ("n0", "n1", "n2")
PHOTOS = tuple(f"shared:image:{i}" for i in range(4))
LABEL_OF_DEPARTMENT = {"alpha": "bird", "beta": "wetland"}
EXPECTED_LABELS = {"bird", "wetland"}
CHECKS = ("fresh_target", "failures_explicit", "nothing_pending", "acked_labels_kept",
          "all_copies_have_both", "no_extra_labels", "archive_once_each")


def find_runs(path):
    """Yield every run folder at or below path (a run folder has summary.json and observations.jsonl)."""
    if os.path.isfile(os.path.join(path, "summary.json")) and os.path.isfile(os.path.join(path, "observations.jsonl")):
        yield path
        return
    for name in sorted(os.listdir(path)):
        child = os.path.join(path, name)
        if os.path.isdir(child):
            yield from find_runs(child)


def label_list(value):
    """The lab stores a record's labels as one comma-separated string, e.g. "bird,wetland"."""
    return [label for label in (value or "").split(",") if label]


def bucket(o):
    if o.get("status") in (None, "pending"):
        return "pending"
    elapsed = o.get("elapsed")
    if elapsed is None or float(elapsed) > LIMIT_SECONDS:
        return "late"
    if o["status"] != "completed":
        return "explicit"
    # A refused storage write does not fail the request: it still says "completed".
    return "fresh" if o.get("write_acknowledged") is True else "unacked"


def check(run):
    with open(os.path.join(run, "config.json")) as f:
        config = json.load(f)
    with open(os.path.join(run, "summary.json")) as f:
        summary = json.load(f)
    with open(os.path.join(run, "observations.jsonl")) as f:
        observations = [json.loads(line) for line in f if line.strip()]

    faults = [fault["name"] for fault in sorted(config.get("faults") or [], key=lambda fault: fault["at"])]
    offered = len(observations)
    need = math.ceil(0.95 * offered) if faults else offered
    buckets = Counter(bucket(o) for o in observations)

    # Final copies on each node.
    copies = (summary.get("week06") or {}).get("shared_labels") or {}
    copies_with_both, extra_labels = 0, []
    for node in NODES:
        for photo in PHOTOS:
            labels = label_list((copies.get(node) or {}).get(photo))
            if EXPECTED_LABELS <= set(labels):
                copies_with_both += 1
            if set(labels) - EXPECTED_LABELS or len(labels) != len(set(labels)):
                extra_labels.append(f"{node}/{photo}={','.join(labels)}")

    # An acknowledged addition must survive on every copy, not just somewhere.
    lost_acked = []
    for o in observations:
        if o.get("write_acknowledged") is True and o.get("storage_key") in PHOTOS:
            label = LABEL_OF_DEPARTMENT[o["tenant"]]
            for node in NODES:
                if label not in label_list((copies.get(node) or {}).get(o["storage_key"])):
                    lost_acked.append(f"{o['request']}@{node}")

    # Archive: one record per completed request, keyed by its event identity "<request>:completed".
    messaging = summary.get("messaging") or {}
    archive_enabled = "archive" in (config.get("event_uses") or [])
    archive = (messaging.get("state") or {}).get("archive") or {}
    records_per_identity = Counter(json.loads(record).get("event_id") for record in archive.values())
    completed_identities = {o["request"] + ":completed" for o in observations if o.get("status") == "completed"}
    missing = completed_identities - set(records_per_identity)
    repeated = [identity for identity, n in records_per_identity.items() if n > 1]

    finished = [float(o["elapsed"]) for o in observations
                if bucket(o) != "pending" and o.get("elapsed") is not None]
    counts = summary.get("counts") or {}
    result = {
        "run": os.path.relpath(run),
        "schedule": " -> ".join(faults) or "baseline",
        "offered": offered,
        "need": need,
        "fresh": buckets["fresh"],
        "explicit_fail": buckets["explicit"],
        "completed_unacked": buckets["unacked"],
        "late": buckets["late"],
        "pending": buckets["pending"],
        "max_elapsed": round(max(finished, default=0.0), 3),
        "nodes_with_both": f"{copies_with_both}/12",
        "extra_or_repeated_labels": extra_labels,
        "acked_label_missing": lost_acked[:10],
        "archive_on": archive_enabled,
        "archive_records": len(archive),
        "archive_ids": len(records_per_identity),
        "archive_repeated_ids": len(repeated),
        "archive_missing": len(missing),
        "duplicates_suppressed": (messaging.get("counters") or {}).get("duplicates_suppressed"),
        "retries": counts.get("retries", 0),
        "runner_rejections": counts.get("runner_rejections", 0),
        "statuses": dict(Counter(o.get("status") for o in observations)),
        "storage_rpcs": (summary.get("week06") or {}).get("rpc_count"),
        "p95": (summary.get("latency") or {}).get("p95"),
    }
    passed = {
        "fresh_target": buckets["fresh"] >= need,
        "failures_explicit": buckets["unacked"] == buckets["late"] == buckets["pending"] == 0,
        "nothing_pending": buckets["pending"] == 0,
        "acked_labels_kept": not lost_acked,
        "all_copies_have_both": copies_with_both == 12,
        "no_extra_labels": not extra_labels,
        "archive_once_each": archive_enabled and bool(archive) and not repeated and not missing,
    }
    for name in CHECKS:
        result[name] = "met" if passed[name] else "not met"
    result["all_met"] = "met" if all(passed.values()) else "not met"
    return result


def table_row(r):
    failed = [name for name in CHECKS if r[name] != "met"]
    return (f"{r['schedule'][:58]:58} fresh {r['fresh']:>3}/{r['offered']:<3} need {r['need']:>3} "
            f"explicit {r['explicit_fail']:>2} unacked {r['completed_unacked']:>2} late {r['late']:>2} pending {r['pending']:>2} "
            f"labels {r['nodes_with_both']:>5} archive {r['archive_records']:>3}/{r['archive_ids']:>3} | "
            f"{'all met' if not failed else 'not met: ' + ', '.join(failed)}")


def main(args):
    paths = [a for a in args if a != "--table"]
    if not paths:
        print(__doc__)
        return 2
    for path in paths:
        for run in find_runs(path):
            r = check(run)
            print(table_row(r) if "--table" in args else json.dumps(r))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
