"""Print the report's matrix tables (markdown) from the three final matrices.

Usage: python3 report_tables.py EVIDENCE_FOLDER   (the submission_evidence/use_case_3 folder)

Writes three things to stdout:
  1. the 16-schedule table: unprotected (U) next to protected (P), with the locked predictions
  2. original order (P) against changed order (O) for the schedules the report compares
  3. one totals line per matrix
Every number comes from check_requirements.py; queue and retry counts come from summary.json.
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
U, P, O = "matrix-20261212-170245-49aff6", "matrix-20261212-170314-9b88b0", "matrix-20261212-170349-1c025a"
LETTER = {"network-split": "A", "slow-documents": "B", "duplicate-events": "C"}
TEMPLATE_ORDER = ["baseline", "A", "B", "C", "A→B", "B→A", "A→C", "C→A", "B→C", "C→B",
                  "A→B→C", "A→C→B", "B→A→C", "B→C→A", "C→A→B", "C→B→A"]
LINK = "submission_evidence/use_case_3/{}/summary.json"


def checked(evidence, matrix):
    """check_requirements.py results for one matrix, keyed by schedule in letters, e.g. "A→B"."""
    output = subprocess.run([sys.executable, os.path.join(HERE, "check_requirements.py"), matrix],
                            capture_output=True, text=True, cwd=evidence, check=True).stdout
    by_schedule = {}
    for line in output.splitlines():
        r = json.loads(line)
        name = "baseline" if r["schedule"] == "baseline" else "→".join(LETTER[f] for f in r["schedule"].split(" -> "))
        by_schedule[name] = r
    return by_schedule


def failures(r):
    return {status: n for status, n in r["statuses"].items() if status != "completed"}


def matrix_cell(r):
    text = f"[{r['fresh']}/{r['offered']} fresh]({LINK.format(r['run'])})"
    if failures(r):
        text += " (" + ", ".join(f"{n} {status}" for status, n in failures(r).items()) + ")"
    return text + f"; labels {r['nodes_with_both']}; archive {r['archive_records']} for {r['archive_ids']} ids; **{r['all_met']}**"


def main(evidence):
    u, p, o = (checked(evidence, m) for m in (U, P, O))

    print("| Schedule | Prediction (U / P) | Without protections (U) | With protections (P) |")
    print("| --- | --- | --- | --- |")
    for name in TEMPLATE_ORDER:
        if name == "baseline":
            prediction = "60/60 / 60/60"
        elif "B" in name:
            prediction = "fresh below 57 / all met"
        else:
            prediction = "all met / all met"
        print(f"| {'No problem' if name == 'baseline' else name} | {prediction} | {matrix_cell(u[name])} | {matrix_cell(p[name])} |")

    print()
    print("| Schedule | Order | Fresh | Failures | Queue entries | Retries | Runner refusals | Peak waiting | p95 (s) | Slowest (s) |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for name in ["B", "A→B", "B→A→C", "C→A→B", "A→B→C"]:
        for order, rows in (("original", p), ("changed", o)):
            r = rows[name]
            with open(os.path.join(evidence, r["run"], "summary.json")) as f:
                summary = json.load(f)
            counts = summary["counts"]
            failed = ", ".join(f"{n} {status}" for status, n in failures(r).items()) or "none"
            print(f"| {name} | {order} | [{r['fresh']}/{r['offered']}]({LINK.format(r['run'])}) | {failed} | "
                  f"{counts.get('entered_queue', 0)} | {counts.get('retries', 0)} | {counts.get('runner_rejections', 0)} | "
                  f"{counts.get('peak_waiting', 0)} | {summary['latency']['p95']:.2f} | {r['max_elapsed']:.2f} |")

    print()
    for label, rows in (("U", u), ("P", p), ("O", o)):
        runs = rows.values()
        print(f"{label}: worst fault schedule {min(r['fresh'] for k, r in rows.items() if k != 'baseline')}/60; "
              f"non-fresh total {sum(r['offered'] - r['fresh'] for r in runs)}; "
              f"schedules not met {[k for k, r in rows.items() if r['all_met'] != 'met']}; "
              f"pending {sum(r['pending'] for r in runs)}; unacked {sum(r['completed_unacked'] for r in runs)}; "
              f"late {sum(r['late'] for r in runs)}; all 12/12: {all(r['nodes_with_both'] == '12/12' for r in runs)}; "
              f"archive repeated {sum(r['archive_repeated_ids'] for r in runs)}, missing {sum(r['archive_missing'] for r in runs)}; "
              f"acked labels kept everywhere: {all(r['acked_labels_kept'] == 'met' for r in runs)}; "
              f"no extra labels: {all(r['no_extra_labels'] == 'met' for r in runs)}; "
              f"slowest {max(r['max_elapsed'] for r in runs)} s")


if __name__ == "__main__":
    main(sys.argv[1])
