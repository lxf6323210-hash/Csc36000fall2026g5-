"""Check case 3 run folders (or matrix folders) against use_cases/use_case_3.md.
Usage: python3 check3b.py PATH [PATH ...]   (a run folder, a matrix folder, or a parent)"""
import json, sys, os, math, collections

def runs_under(p):
    if os.path.exists(os.path.join(p, 'summary.json')) and os.path.exists(os.path.join(p, 'observations.jsonl')):
        yield p; return
    for d in sorted(os.listdir(p)):
        q = os.path.join(p, d)
        if os.path.isdir(q): yield from runs_under(q)

def check(run):
    s = json.load(open(os.path.join(run, 'summary.json')))
    c = json.load(open(os.path.join(run, 'config.json')))
    obs = [json.loads(l) for l in open(os.path.join(run, 'observations.jsonl'))]
    labels = s['week06']['shared_labels']
    rec_total = sum(len(v) for v in labels.values())
    rec_both = sum(1 for n in labels for v in labels[n].values() if {'bird','wetland'} <= set(v.split(',')))
    offered = len(obs)
    st = collections.Counter(o.get('status') for o in obs)
    def el(o): return o.get('elapsed') if o.get('elapsed') is not None else 99
    fresh = sum(1 for o in obs if o.get('status')=='completed' and o.get('write_acknowledged') and el(o) <= 15)
    explicit_fail = sum(1 for o in obs if o.get('status') not in ('completed', None, 'pending') and el(o) <= 15)
    late_or_unack = offered - fresh - explicit_fail
    pending = sum(1 for o in obs if o.get('status') in (None,'pending'))
    m = s.get('messaging', {}) or {}
    ctr = m.get('counters', {}) or {}
    arch_updates = ctr.get('archive_updates')
    arch = (m.get('state', {}) or {}).get('archive', {}) or {}
    ids = collections.Counter(json.loads(v).get('event_id') for v in arch.values())
    arch_records = len(arch); arch_unique = len(ids); arch_dupes = sum(1 for v in ids.values() if v > 1)
    completed_ids = {o.get('request') + ':completed' for o in obs if o.get('status') == 'completed'}
    missing = len(completed_ids - set(ids))
    faults = [f['name'] for f in sorted(c.get('faults') or [], key=lambda f: f['at'])]
    need = offered if not faults else math.ceil(0.95*offered)
    archive_ok = bool(arch) and arch_records == arch_unique and arch_dupes == 0 and missing == 0
    labels_ok = rec_both == rec_total == 12
    resp_ok = fresh >= need and late_or_unack == 0 and pending == 0
    return dict(run=os.path.relpath(run), schedule='->'.join(faults) or 'none',
        fresh15=f'{fresh}/{offered}', need=need, explicit_fail=explicit_fail, late_or_unacked=late_or_unack, pending=pending,
        statuses=dict(st), both_labels=f'{rec_both}/{rec_total}', archive=f'{arch_records} rec / {arch_unique} ids / {arch_dupes} dup ids / {missing} missing',
        dup_suppressed=ctr.get('duplicates_suppressed'), p95=(s.get('latency') or {}).get('p95'),
        RESP='PASS' if resp_ok else 'FAIL', DATA='PASS' if labels_ok else 'FAIL', ARCHIVE='PASS' if archive_ok else 'FAIL')

if __name__ == '__main__':
    for p in sys.argv[1:]:
        for r in runs_under(p):
            print(json.dumps(check(r)))
