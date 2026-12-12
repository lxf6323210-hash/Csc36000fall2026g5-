"""Per-photograph reconciliation for one case 3 run (markdown to stdout).

Usage: python3 reconcile.py RUN_FOLDER

For each of the four photographs it shows:
  - the final labels on n0, n1 and n2            (summary.json, week06.shared_labels)
  - each department's additions, acknowledged or not  (observations.jsonl)
  - archive records and distinct event identities  (summary.json, messaging.state.archive)
The archive is matched to a photograph through the request id each record carries.
"""
import json
import os
import sys
from collections import Counter, defaultdict


def main(run):
    with open(os.path.join(run, "summary.json")) as f:
        summary = json.load(f)
    with open(os.path.join(run, "config.json")) as f:
        config = json.load(f)
    with open(os.path.join(run, "observations.jsonl")) as f:
        observations = [json.loads(line) for line in f if line.strip()]

    copies = summary["week06"]["shared_labels"]
    photo_of_request = {o["request"]: o.get("storage_key") for o in observations}

    acked, not_acked = defaultdict(Counter), defaultdict(Counter)
    for o in observations:
        if o.get("storage_key") is not None:
            side = acked if o.get("write_acknowledged") else not_acked
            side[o["storage_key"]][o["tenant"]] += 1

    records, identities = Counter(), defaultdict(set)
    for raw in (summary.get("messaging", {}).get("state", {}).get("archive") or {}).values():
        record = json.loads(raw)
        photo = photo_of_request.get(record.get("request_id"))
        records[photo] += 1
        identities[photo].add(record.get("event_id"))

    completed = {o["request"] + ":completed" for o in observations if o.get("status") == "completed"}
    archived = set().union(*identities.values())
    faults = sorted(config.get("faults") or [], key=lambda fault: fault["at"])
    schedule = " -> ".join(fault["name"] for fault in faults) or "baseline"

    print(f"# Reconciliation: {os.path.basename(os.path.normpath(run))} ({schedule})\n")
    print("| Photograph | n0 | n1 | n2 | Alpha (bird) acked / not | Beta (wetland) acked / not | Archive records | Distinct archived identities |")
    print("|---|---|---|---|---|---|---|---|")
    for photo in sorted(copies["n0"]):
        print(f"| {photo} | {copies['n0'].get(photo)} | {copies['n1'].get(photo)} | {copies['n2'].get(photo)} | "
              f"{acked[photo]['alpha']} / {not_acked[photo]['alpha']} | {acked[photo]['beta']} / {not_acked[photo]['beta']} | "
              f"{records[photo]} | {len(identities[photo])} |")
    print(f"\nCompleted requests: {len(completed)}. Archived identities: {len(archived)}. "
          f"Completed but not archived: {len(completed - archived)}. Archived but not completed: {len(archived - completed)}. "
          f"Archive records beyond one per identity: {sum(records.values()) - len(archived)}. "
          f"Duplicates suppressed by the reader: {summary['messaging']['counters'].get('duplicates_suppressed', 0)}.")


if __name__ == "__main__":
    main(sys.argv[1])
