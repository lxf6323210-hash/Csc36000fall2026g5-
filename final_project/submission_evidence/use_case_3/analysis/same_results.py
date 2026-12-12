"""Compare two runs, or two matrices, request by request.

Usage: python3 same_results.py FOLDER_A FOLDER_B

For each pair of runs it compares every submission's request id, submission number,
status, elapsed time, attempts, write_acknowledged and storage_key, and the whole
summary.json. Prints one line per run and exits with 1 if anything differs.
"""
import json
import os
import sys

FIELDS = ("request", "submission", "status", "elapsed", "attempts", "write_acknowledged", "storage_key")


def runs_in(folder):
    """A run folder maps to itself; a matrix folder maps each child name to its folder."""
    if os.path.isfile(os.path.join(folder, "summary.json")):
        return {"": folder}
    return {name: os.path.join(folder, name) for name in sorted(os.listdir(folder))
            if os.path.isfile(os.path.join(folder, name, "summary.json"))}


def submissions(run):
    with open(os.path.join(run, "observations.jsonl")) as f:
        return [tuple(json.loads(line).get(field) for field in FIELDS) for line in f if line.strip()]


def summary(run):
    with open(os.path.join(run, "summary.json")) as f:
        return json.load(f)


def main(folder_a, folder_b):
    a, b = runs_in(folder_a), runs_in(folder_b)
    differences = 0
    for name in sorted(set(a) | set(b)):
        if name not in a or name not in b:
            print(f"{name}: missing on one side")
            differences += 1
            continue
        same_requests = submissions(a[name]) == submissions(b[name])
        sa, sb = summary(a[name]), summary(b[name])
        changed = [key for key in sorted(set(sa) | set(sb)) if sa.get(key) != sb.get(key)]
        print(f"{name or 'run'}: {len(submissions(a[name]))} requests {'identical' if same_requests else 'DIFFER'}; "
              f"summary {'identical' if not changed else 'differs in ' + ','.join(changed)}")
        differences += (not same_requests) + bool(changed)
    return 1 if differences else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
