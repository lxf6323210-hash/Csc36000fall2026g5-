"""Print one line of raw numbers per Dec 12 single run listed in runlog.txt.

Usage: python3 run_facts.py   (run from the repository root, where final_project/ is)

Used to check the numbers quoted in the report: statuses, unacknowledged writes per
department, slowest failure, p95, storage messages, queue and retry counts, messaging
counters, and archive records against distinct identities.
"""
import json
import os
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
COUNTS = ("entered_queue", "retries", "runner_rejections", "peak_waiting", "peak_ai_worker_active",
          "ai_worker_starts", "week06_view_mismatches", "transport_attempts")


def dec12_single_runs():
    """runlog.txt lines look like: time | tag | folder | command."""
    with open(os.path.join(HERE, "runlog.txt")) as f:
        for line in f:
            parts = line.rstrip("\n").split(" | ")
            if len(parts) == 4 and parts[0].startswith("2026-12-12") and "/run-" in parts[2]:
                yield parts[1], parts[2]


def main():
    for tag, folder in dec12_single_runs():
        with open(os.path.join(folder, "summary.json")) as f:
            s = json.load(f)
        with open(os.path.join(folder, "observations.jsonl")) as f:
            obs = [json.loads(line) for line in f if line.strip()]
        statuses = Counter(o["status"] for o in obs)
        unacked = Counter(o["tenant"] for o in obs if o["status"] == "completed" and not o.get("write_acknowledged"))
        fresh = sum(1 for o in obs if o["status"] == "completed" and o.get("write_acknowledged") and o["elapsed"] <= 15)
        slowest_failure = max([o["elapsed"] for o in obs if o["status"] != "completed"], default=0)
        counts = {k: v for k, v in s["counts"].items() if k in COUNTS and v}
        messaging = {k: v for k, v in s["messaging"]["counters"].items() if v and k != "deliveries"}
        archive = (s["messaging"].get("state") or {}).get("archive") or {}
        identities = {json.loads(record).get("event_id") for record in archive.values()}
        print(f"{tag} | fresh {fresh}/{len(obs)} | {dict(statuses)} | unacked {dict(unacked)} | "
              f"slowest failure {slowest_failure:.2f} | p95 {s['latency']['p95']} | rpc {s['week06']['rpc_count']} | "
              f"{counts} | messaging {messaging} | archive {len(archive)} ids {len(identities)} | "
              f"outbox pending {s['messaging']['outbox_pending']}")


if __name__ == "__main__":
    main()
