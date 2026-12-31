"""Recompute paired effects using only publishable ranks and slot counts."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
import random

ARMS = ('BM25', 'CF', 'CF_cap', 'CF_anchor', 'CF_anchor_cap')
PRIMARY = ARMS[-1]
KS = (1, 5, 10, 50)
ROOT = Path('results')


def ranks(row, arm):
    return [int(x) for x in row[arm].split()]


def hit(row, arm, k):
    return int(min(ranks(row, arm)) <= k)


def validate(r):
    n = int(r['targets'])
    assert n > 0 and int(r['methods']) >= max(50, n)
    assert r['cohort'] in ('confirmed', 'proposal')
    assert int(r['pre_open_ms']) > 0 and int(r['open_attach_ms']) > 0
    assert int(r['attach_resolve_ms']) >= 0
    if r['cohort'] == 'confirmed':
        assert int(r['resolve_post_ms']) > 0 and not r['reason']
    else:
        assert r['reason']
    for arm in ARMS:
        positions = ranks(r, arm)
        found = [i for i in positions if i != 51]
        assert len(positions) == n and all(1 <= i <= 51 for i in positions)
        assert len(set(found)) == len(found)
        assert hit(r, arm, 1) == hit(r, 'BM25', 1)
        slots = int(r[arm + '_entries'])
        gained = sum(old == 51 and new < 51 for old, new in zip(ranks(r, 'BM25'), positions))
        lost = sum(new == 51 and old < 51 for old, new in zip(ranks(r, 'BM25'), positions))
        assert max(gained, lost) <= slots <= 15
        assert slots <= int(r[arm + '_promotions']) <= 15


def metrics(rows, arm):
    output = dict(new=0, promoted=0, target_gained=0, target_lost=0, targets_found=0,
                  promoted_targets=0, cases_losing_target=0, joint_hits_losing_target=0)
    for r in rows:
        old, new = ranks(r, 'BM25'), ranks(r, arm)
        output['new'] += int(r[arm + '_entries'])
        output['promoted'] += int(r[arm + '_promotions'])
        output['promoted_targets'] += int(r[arm + '_promoted_targets'])
        output['targets_found'] += sum(y <= 50 for y in new)
        output['target_gained'] += sum(x > 50 >= y for x, y in zip(old, new))
        lost = sum(y > 50 >= x for x, y in zip(old, new))
        output['target_lost'] += lost
        output['cases_losing_target'] += int(lost > 0)
        output['joint_hits_losing_target'] += int(lost > 0 and min(new) <= 50)
    output['new_unlabeled'] = output['new'] - output['target_gained']
    output['unlabeled'] = 50 * len(rows) - output['targets_found']
    for k in KS:
        pairs = Counter((hit(r, 'BM25', k), hit(r, arm, k)) for r in rows)
        output[str(k)] = dict(hits=pairs[1, 1] + pairs[0, 1], both=pairs[1, 1],
                              neither=pairs[0, 0], wins=pairs[0, 1], losses=pairs[1, 0])
    return output


def interval(rows, k):
    by_project = defaultdict(list)
    for r in rows:
        by_project[r['project']].append(hit(r, PRIMARY, k) - hit(r, 'BM25', k))
    blocks = [(len(v), sum(v)) for _, v in sorted(by_project.items())]
    n, d = len(rows), sum(gain for _, gain in blocks)
    stat = dict(delta_pp=round(100 * d / n, 4) if n else None)
    if len(blocks) < 2:
        return stat
    rng = random.Random(20261231)
    draws = []
    for _ in range(10000):
        picked = rng.choices(blocks, k=len(blocks))
        draws.append(100 * sum(b for _, b in picked) / sum(a for a, _ in picked))
    draws.sort()
    leave = [100 * (d-b) / (n-a) for a, b in blocks]
    stat.update(bootstrap_pp=[round(draws[i], 4) for i in (249, 9749)],
                leave_one_out_pp=[round(min(leave), 4), round(max(leave), 4)])
    return stat


def brief(rows):
    a = metrics(rows, PRIMARY)
    return dict(n=len(rows), at10=a['10'], at50=a['50'],
                gained=a['target_gained'], lost=a['target_lost'])


def cohort(rows):
    arms = {arm: metrics(rows, arm) for arm in ARMS}
    for model in arms.values():
        assert model['targets_found'] == (arms['BM25']['targets_found'] +
                                          model['target_gained'] - model['target_lost'])
    projects = sorted({r['project'] for r in rows})
    slices = {'no_insertion': [r for r in rows if not int(r['insertions'])],
              'with_insertion': [r for r in rows if int(r['insertions'])],
              'pre_2016': [r for r in rows if r['opened'] < '2016'],
              'from_2016': [r for r in rows if r['opened'] >= '2016'],
              'member': [r for r in rows if int(r['symbol'])],
              'stack': [r for r in rows if int(r['stack'])],
              'diagnostic': [r for r in rows if int(r['diagnostic'])],
              'file_line': [r for r in rows if int(r['file_line'])]}
    return dict(n=len(rows), targets=sum(int(r['targets']) for r in rows),
                arms=arms, projects={p: brief([r for r in rows if r['project'] == p]) for p in projects},
                slices={k: brief(v) for k, v in slices.items()},
                delta={str(k): interval(rows, k) for k in (10, 50)})


def report():
    with (ROOT / 'paired.csv').open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len({row['id'] for row in rows})
    for r in rows:
        validate(r)
    return {c: cohort([r for r in rows if r['cohort'] == c]) for c in ('confirmed', 'proposal')}
