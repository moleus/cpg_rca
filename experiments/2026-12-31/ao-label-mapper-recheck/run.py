"""Re-run the static AO experiment offline, emit aggregate evidence only."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import bridge
from inputs import HOME, PINS, ROOT, check, digest, read, rows
from reference import compare

ARMS = ('BM25', 'CF_anchor_cap')
KS = (1, 5, 10, 50)
LOCKS = {'.diff': '9f7e819dbc57b92b796f7418fcece9e553f7e362ad7b3b9938855524e9d13ac3',
         '.src.patch': '46ee51a25525660357fe7af38998656c7921cc0546f1e7b1e4823e9d21a2ee9e',
         '.jar': '11cbda4e782cd961398290e17d60eaca963400fecfbc5d2603360763567cda99'}


def seal(obj):
    return digest(json.dumps(obj, sort_keys=True, separators=(',', ':')).encode())


def verify(cache):
    out = {}
    for suffix, lock in LOCKS.items():
        files = sorted(cache.glob('*' + suffix))
        sha = digest(''.join(f.name + ' ' + digest(f.read_bytes()) + '\n' for f in files).encode())
        check(sha == lock, 'input panel drift ' + suffix)
        out[suffix] = dict(count=len(files), bytes=sum(f.stat().st_size for f in files), sha256=sha)
    check(digest((HOME/'PROTOCOL.md').read_bytes()) ==
          '4474b83adda828852464b60927c8618a6c287428718a9bd8fd755741934d80ff', 'protocol drift')
    return out


def available_orders(pin):
    rev, directory = PINS[pin]
    names = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', rev,
                                     'experiments/2026-12-31/' + directory], cwd=ROOT).decode().splitlines()
    check(names, 'missing experiment')
    count = sum(x.endswith(('/prediction.json', '.prediction.json')) for x in names)
    ledgers = sum(x.endswith('/blind.json') for x in names)
    check(count == ledgers == 0, 'prediction evidence changed, re-audit required')
    return dict(predictions=count, ledgers=ledgers)


def confusion(predicted, states):
    direct = {key for key, state in states.items() if state == 'direct'}
    pred = set(predicted)
    check(len(pred) == len(predicted) and pred <= states.keys(), 'unknown or duplicate prediction')
    tp = len(pred & direct)
    fp = sum(states[key] == 'unchanged' for key in pred)
    ins = sum(states[key] == 'insertion' for key in pred)
    return Counter(predicted=len(pred), tp=tp, fp=fp, fn=len(direct - pred),
                   insertion_included=ins, other_unresolved_included=len(pred) - tp - fp - ins)


def strata(states):
    values = set(states.values()) - {'unchanged'}
    if values == {'direct'}:
        return 'direct_only'
    if values == {'insertion'}:
        return 'insertion_only'
    if values == {'insertion', 'direct'}:
        return 'mixed'
    return 'structural_review'


def archived_hits(rows_, k, rule='any'):
    # Historical outcomes *as published*. No replacement ranks or synthetic slots.
    hits = Counter(n=len(rows_), baseline=0, challenger=0, wins=0, losses=0, ties=0)
    for row in rows_:
        def hit(arm):
            if 'case' in row:
                check(rule == 'any' or int(row['n_gold']) == 1, 'B all unavailable')
                rank = int(row[arm + '_first'])
            else:
                ranks = list(map(int, row[arm].split()))
                check(len(ranks) == int(row['targets']) and all(1 <= i <= 51 for i in ranks)
                      and len([i for i in ranks if i <= 50]) == len({i for i in ranks if i <= 50}),
                      'inconsistent ranks')
                rank = (min if rule == 'any' else max)(ranks)
            return rank <= k
        a, b = map(hit, ARMS)
        hits.update(baseline=int(a), challenger=int(b), wins=int(b and not a),
                    losses=int(a and not b), ties=int(a == b))
    return dict(hits)


def group_report(cases):
    categories, states, status, miss, prior = Counter(), Counter(), Counter(), Counter(), Counter()
    direct, candidates = Counter(), Counter()
    kept = []
    audit, by_group = [], {}
    for case in cases:
        truth, new = compare(case)
        row = case.row
        classification = strata(truth)
        categories[classification] += 1
        by_group.setdefault(classification, []).append(row)
        states.update(truth.values())
        states['post_only_signatures'] += new
        mapping = case.mapping
        status[mapping['state']] += 1
        ids = {d['id']: bridge.key(d) for d in mapping['declarations']['before']}
        raw_direct = [ids[x] for x in mapping['candidates']['direct']]
        candidates.update(confusion(raw_direct, truth))
        prior.update(confusion(case.prior, truth))
        actual = confusion(case.direct, truth)
        direct.update(actual)
        if actual['fn']:
            miss[mapping['state']] += actual['fn']
        if (case.direct and case.direct == case.prior and classification == 'direct_only'
                and actual['fn'] == actual['fp'] == 0):
            kept.append(row)
        audit.append([case.key, sorted(truth.items()), case.prior, case.direct, mapping])
    check(states['direct'] == direct['tp'] + sum(miss.values()) and
          sum(status.values()) == len(cases), 'state accounting')
    return dict(cases=len(cases), reference_cases=categories, reference_methods=states,
                previous=prior, ah_raw_direct=candidates, ah_direct_projection=direct,
                ah_status=status, missed_direct_by_status=miss,
                ah_abstained=sum(not c.direct for c in cases), audit_sha256=seal(audit),
                original_outcomes_by_reference={g: {k: archived_hits(rr, k) for k in (10, 50)}
                                                for g, rr in by_group.items()},
                original_outcomes_same_targets={rule: {k: archived_hits(kept, k, rule) for k in KS}
                                                for rule in ('any', 'all')})


def cli(cases):
    # A transport check only. No ranking is passed off as a historical list.
    bundle = {}
    for c in cases:
        d = c.mapping
        ids = [row['id'] for row in d['declarations']['before'] if bridge.key(row) in c.direct]
        bundle[c.key] = dict(mapping=d, prediction=ids)
    Path('roundtrip.json').write_text(json.dumps(bundle))
    cmd = [sys.executable, '-B']
    view = subprocess.check_output(cmd + ['projection.py', 'roundtrip.json', '--policy', 'direct'])
    Path('view.json').write_bytes(view)
    raw = subprocess.check_output(cmd + ['eval/metrics.py', '--java-labels', 'view.json',
                                         '--ks', '1,5,10,50'])
    prepared, answer = json.loads(view)['incidents'], json.loads(raw)
    accepted = {c.key for c in cases if c.direct}
    check(len(cases) == answer['submitted'] and set(answer['per_bug']) == accepted,
          'wrong CLI coverage')
    for c in cases:
        expected = sorted(d['id'] for d in c.mapping['declarations']['before']
                          if bridge.key(d) in c.direct)
        check(prepared[c.key]['sets'] == ([expected] if expected else []) and
              answer['status'][c.key] == prepared[c.key]['status'], 'projection mismatch')
    check(all(r['all@50'] for r in answer['per_bug'].values()), 'roundtrip failed')
    return dict(submitted=len(cases), accepted=len(accepted), view_sha256=digest(view),
                result_sha256=digest(raw), predictions='AH direct label loopback, transport control only')


def run(cache, work):
    locks = verify(cache)
    evidence = {pin: available_orders(pin) for pin in ('B', 'J')}
    installed = bridge.install(work)
    sys.path.insert(0, str(work))
    os.chdir(work)
    sys.setrecursionlimit(30000)
    from cases import b_cases, j_cases
    from controls import controls
    checks = controls(confusion)
    b = list(b_cases(cache))
    j = list(j_cases(cache))
    aa, = [r for r in rows('AA', 'bounds.csv') if (r['sample'], r['rule'], r['scenario'], r['k'])
           == ('B', 'any', 'c30', '50')]
    check((aa['n'], aa['delta_min'], aa['delta_max']) == ('41', '0', '2'), 'AA drift')
    j_table = rows('J')
    frame = {'B': rows('B'), 'B_replication': rows('B', 'results/replication/paired.csv'),
             'J': [r for r in j_table if r['cohort'] == 'confirmed'],
             'J_proposal': [r for r in j_table if r['cohort'] == 'proposal']}
    coverage = {}
    for group, records in frame.items():
        audited = [c for c in b + j if c.group == group]
        n = sum(int(r.get('targets') or r['n_gold']) for r in records)
        coverage[group] = dict(previous_cases=len(records), previous_labels=n,
                               static_unknown_cases=len(records)-len(audited),
                               static_unknown_labels=n-sum(len(c.prior) for c in audited),
                               unverified_full_rankings=len(records),
                               historical_any={k: archived_hits(records, k) for k in (10, 50)})
    return dict(inputs=locks, installed=installed, controls=checks, cli_loopback=cli(b+j),
                panel=coverage, B=group_report(b), J=group_report(j),
                AA_c30_any50_conditional_range=[0, 2],
                order_files=evidence, authenticated_full_pairs=0, paired_rescore=None,
                reason='No complete original prediction orders in the public snapshots.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    args = parser.parse_args()
    check(__debug__, 'run with assertions enabled')
    cache = args.cache.resolve()
    with tempfile.TemporaryDirectory(dir=cache.parent) as temp:
        try:
            print(json.dumps(run(cache, Path(temp)), indent=2, sort_keys=True))
        finally:
            os.chdir(HOME)
