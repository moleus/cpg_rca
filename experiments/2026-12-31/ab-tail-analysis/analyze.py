"""Paired first-hit effort on published summaries only. Python 3.12 stdlib."""
import argparse
import csv
import io
import json
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from statistics import mean

from sources import load

BASE, ALT = 'BM25', 'CF_anchor_cap'
ARMS = (BASE, 'CF_cap', 'CF_anchor', ALT)
QUANTILES = (50, 75, 90, 95)
DRAWS, SEED = 10000, 20261231


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def rows(text, id_column):
    records = list(csv.DictReader(io.StringIO(text)))
    require(len({r[id_column] for r in records}) == len(records), 'duplicate case')
    return records


def decode(value):
    """The B/J sentinel 51 means no event observed in 50 positions."""
    value = int(value)
    require(1 <= value <= 51, 'invalid position')
    return None if value == 51 else value


@dataclass(frozen=True)
class Pair:
    project: str
    x: int | None
    y: int | None
    budget: int

    def __post_init__(self):
        require(bool(self.project) and self.budget > 0, 'missing project or budget')
        for r in (self.x, self.y):
            require(r is None or 1 <= r <= self.budget, 'rank outside observation window')

    def at(self, k):
        require(0 < k <= self.budget, 'cap outside observation window')
        return tuple(v if v is not None and v <= k else None for v in (self.x, self.y))


def b_rank(row, arm):
    rank = decode(row[arm + '_first'])
    found, total = int(row[arm + '_targets']), int(row['n_gold'])
    require(int(row['n_methods']) >= 50 and 0 <= found <= total and total > 0
            and (rank is None) == (found == 0), 'B budget or count')
    return rank


def j_rank(row, arm, all_targets=False):
    ranks = list(map(int, row[arm].split()))
    hits = [v for v in ranks if v != 51]
    require(int(row['methods']) >= 50 and len(ranks) == int(row['targets']) > 0
            and len(set(hits)) == len(hits), 'J budget or duplicate hit')
    for v in ranks:
        decode(v)
    return decode(max(ranks) if all_targets else min(ranks))


def read_pairs(name, records, base=BASE, alt=ALT, all_targets=False):
    if name == 'A':
        return [Pair('Gson', r['text'], r['graph'], r['pool']) for r in records]
    if name.startswith('B'):
        require(not all_targets, 'B lacks ranks for additional targets')
        rank = b_rank
    else:
        def rank(r, arm):
            return j_rank(r, arm, all_targets)
    return [Pair(r['project'], rank(r, base), rank(r, alt), 50) for r in records]


def quantiles(observed, denominator=None):
    """Order statistics among all eligible cases. None if censored before p."""
    values = sorted(observed)
    n = len(values) if denominator is None else denominator
    require(len(values) <= n, 'invalid denominator')
    out = []
    for p in QUANTILES:
        i = (p * n + 99) // 100
        out.append(values[i - 1] if 0 < i <= len(values) else None)
    return out


def partition(events):
    # Fixed order throughout: both, baseline only, alternative only, neither.
    counts = Counter((x is not None, y is not None) for x, y in events)
    return [counts[key] for key in ((1, 1), (1, 0), (0, 1), (0, 0))]


def cost(rank, k):
    return k if rank is None else rank


def distribution(values):
    return {'n': len(values), 'mean': mean(values) if values else None,
            'q': quantiles(values), 'frequency': dict(sorted(Counter(values).items()))}


def effort(events, k):
    """Saved slots are positive. Ties in cost do not imply ties in hits."""
    xs, ys = zip(*events)
    both = [(x, y) for x, y in events if x is not None and y is not None]
    saved = [cost(x, k) - cost(y, k) for x, y in events]
    parts = [sum(x-y for x, y in both),
             sum(x-k for x, y in events if x is not None and y is None),
             sum(k-y for x, y in events if x is None and y is not None)]
    require(sum(parts) == sum(saved), 'effort decomposition')
    n = len(events)
    hits = [[r for r in side if r is not None] for side in (xs, ys)]
    cells = partition(events)
    # A hit at the cap beats a miss even though both exhaust the budget.
    faster = sum(x > y for x, y in both)
    slower = sum(x < y for x, y in both)
    return {
        'prefer_alt_base_tied_bothHit_bothMiss':
            [cells[2]+faster, cells[1]+slower, cells[0]-faster-slower, cells[3]],
        'n': n, 'cells': cells, 'hit_delta_pp': 100 * (cells[2]-cells[1]) / n,
        'restricted_means': [sum(cost(v, k) for v in side)/n for side in (xs, ys)],
        'saved_mean': mean(saved), 'saved_totals_both_baseOnly_altOnly': parts,
        'rank_q': [quantiles(side, n) for side in hits],
        'mean_if_hit': [mean(side) if side else None for side in hits],
    }


def describe(pairs, k):
    events = [r.at(k) for r in pairs]
    out = effort(events, k)
    out['hit_distributions'] = [distribution([v for v in side if v is not None])
                                for side in zip(*events)]
    out['censored_effort_fraction'] = [
        sum(v is None for v in side)*k / sum(cost(v, k) for v in side)
        for side in zip(*events)]
    out['saved'] = distribution([cost(x, k)-cost(y, k) for x, y in events])
    both = [(x, y) for x, y in events if x is not None and y is not None]
    out['both_hit'] = {
        'rank_means': [mean(col) for col in zip(*both)] if both else [None, None],
        'rank_q': [quantiles([r[i] for r in both]) for i in range(2)],
        'saved': distribution([x-y for x, y in both]),
    }
    out['unilateral_hit_q'] = [quantiles([x for x, y in events if x and y is None]),
                               quantiles([y for x, y in events if y and x is None])]
    out['uncertainty'] = cluster(pairs, k)
    return out


def cluster(pairs, k):
    """Sample projects, keeping both rankings and all cases with multiplicity."""
    blocks = defaultdict(list)
    for r in pairs:
        blocks[r.project].append(r.at(k))
    totals = []
    for project in sorted(blocks):
        events = blocks[project]
        _, l, w, _ = partition(events)
        totals.append((len(events), sum(cost(x, k)-cost(y, k) for x, y in events), w-l))
    m = len(totals)
    out = {'projects': m, 'bootstrap95': None}

    def estimate(sample):
        n, saved, hits = map(sum, zip(*sample))
        return saved / n, 100 * hits / n

    if m > 1:
        loo = [estimate(totals[:i] + totals[i+1:]) for i in range(m)]
        out['leave_one_project_out_range'] = [[min(a), max(a)] for a in zip(*loo)]
    if m >= 5:
        rng = random.Random(SEED)
        draws = [estimate(rng.choices(totals, k=m)) for _ in range(DRAWS)]
        out['bootstrap95'] = [[s[DRAWS//40 - 1], s[39*DRAWS//40 - 1]]
                              for s in map(sorted, zip(*draws))]
    return out


def compact(pairs, k=50):
    out = effort([r.at(k) for r in pairs], k)
    return {f: out[f] for f in ('n', 'cells', 'restricted_means', 'saved_mean',
                               'saved_totals_both_baseOnly_altOnly')}


def exact(name, records):
    pairs = read_pairs(name, records)
    caps = [10, 50]
    if name == 'A':
        caps.append(min(r.budget for r in pairs))
    result = {'caps': {k: describe(pairs, k) for k in caps},
              'cells_at': {k: partition(r.at(k) for r in pairs) for k in (1, 5, 10, 20, 50)}}
    size = {'A': 'targets', 'B': 'n_gold', 'B_rep': 'n_gold'}.get(name, 'targets')
    singles = [r for r in records if int(r[size]) == 1]
    result['single_target'] = compact(read_pairs(name, singles))
    if name == 'A':
        return result
    gap = 'insertions' if name.startswith('J') else 'has_gap'
    no_gap = [r for r in records if not int(r[gap])]
    strict = [r for r in no_gap if int(r[size]) == 1]
    result['no_gap'] = compact(read_pairs(name, no_gap))
    result['no_gap_single'] = {}
    for ref in ARMS[:-1]:
        subset = read_pairs(name, strict, base=ref)
        result['no_gap_single'][ref] = dict(compact(subset), uncertainty=cluster(subset, 50))
    # Stronger text references. Class/file + cap isolates adding anchors.
    # CF_anchor isolates adding the promotion cap with anchors already present.
    result['other_text_references'] = {}
    for base in ARMS[1:-1]:
        strong = read_pairs(name, records, base=base)
        result['other_text_references'][base] = {
            k: dict(compact(strong, k), uncertainty=cluster(strong, k)) for k in caps}
    if name.startswith('J'):
        all_pairs = read_pairs(name, records, all_targets=True)
        result['all_targets'] = {k: compact(all_pairs, k) for k in caps}
    else:
        # Only completion counts at 50 are public for multi-target B.
        result['all_targets_cells_50'] = partition(
            tuple(True if int(r[a+'_targets']) == int(r[size]) else None for a in (BASE, ALT))
            for r in records)
    return result


def interval_difference(x, y, denominator):
    return [(x[0]-y[1])/denominator, (x[1]-y[0])/denominator]


def grouped_arm(counts, n, covered, known):
    """Bound ranks within [1], [2,5], [6,10] without filling in missing rows."""
    require(0 <= counts[0] <= counts[1] <= counts[2] <= covered <= n, 'margins')
    lower, upper = [], []
    prev, prev_count = 0, 0
    for end, count in zip((1, 5, 10), counts):
        observed = [v for v in known if prev < v <= end]
        residual = count - prev_count - len(observed)
        require(residual >= 0, 'swaps inconsistent with marginals')
        lower += observed + [prev+1] * residual
        upper += observed + [end] * residual
        prev, prev_count = end, count
    require(sum(v > 10 for v in known) <= covered - counts[-1], 'too many known misses')
    totals = [sum(lower), sum(upper)]
    result = {'hits': counts[-1], 'hit_sum_bounds': totals,
              'hit_mean_bounds': [v/counts[-1] for v in totals] if counts[-1] else None}
    for label, m in [('full', n), ('pool_present', covered)]:
        result[label] = {
            'restricted_mean_bounds': [(v+(m-counts[-1])*10)/m for v in totals],
            'rank_q_bounds': list(zip(quantiles(lower, m), quantiles(upper, m))),
        }
    return result


def graph_pool(source, triples, known_contrast=None):
    ep = source['endpoints']
    require([e['k'] for e in ep] == [1, 5, 10], 'expected three cutoffs')
    n, covered = ep[-1]['n'], source['errors']['coverage']
    absent = n - covered
    require(absent == source['errors']['missing'], 'pool exclusions')
    known = dict(zip('TDG', zip(*triples))) if triples else {a: () for a in 'TDG'}
    arms = {a: grouped_arm([e[a] for e in ep], n, covered, known[a]) for a in 'TDG'}
    out = {'n': n, 'pool_present': covered, 'pool_absent': absent,
           'known_triples': len(triples), 'arms': arms}
    for contrast in ('G-T', 'G-D', 'D-T'):
        alt, base = contrast.split('-')
        cells = {}
        for e in ep:
            t = e['tests'][contrast]
            b, l, w, z = [t[k] for k in ('both', 'loss', 'win', 'neither')]
            require(e['n'] == b+l+w+z == n and b+l == e[base]
                    and b+w == e[alt] and z >= absent, 'invalid paired summary')
            cells[e['k']] = [b, l, w, z]
            partial = partition((x if x <= e['k'] else None, y if y <= e['k'] else None)
                                for x, y in zip(known[base], known[alt]))
            require(all(p <= v for p, v in zip(partial, [b, l, w, z-absent])),
                    'known rows contradict cell counts')
        b, l, w, z = cells[10]
        # Opposite endpoints give conservative outer bounds on mean savings.
        totals = {a: [v + 10*(n-arms[a]['hits']) for v in arms[a]['hit_sum_bounds']]
                  for a in (base, alt)}
        result = {
            'cells_at': cells, 'both_miss_pool_present_10': z-absent,
            'hit_delta_pp_10': 100*(w-l)/n,
            'net_hits_10': w-l,
            'saved_total_bounds': interval_difference(totals[base], totals[alt], 1),
            'saved_bounds': interval_difference(totals[base], totals[alt], n),
            'pool_present_saved_bounds': interval_difference(totals[base], totals[alt], covered)
        }
        if contrast == known_contrast:
            swaps = list(zip(known[base], known[alt]))
            require(len(swaps) == w+l and all((x <= 10) != (y <= 10) for x, y in swaps),
                    'discordant set incomplete')
            gain = sum(10-y for x, y in swaps if y <= 10)
            loss = sum(x-10 for x, y in swaps if x <= 10)
            result['swap_saved_totals_baseOnly_altOnly'] = [loss, gain]
            result['both_hit_saved_mean_bounds'] = [
                (v-loss-gain)/b for v in result['saved_total_bounds']
            ] if b else None
        out[contrast] = result
    return out


def graph(data):
    d, n = json.loads(data['D']), json.loads(data['N'])
    # Only the five M5 T/G discordances have triples in D. No IDs are needed.
    triples = [tuple(map(int, t)) for t in re.findall(r'(\d+)→(\d+)→(\d+)', data['D_doc'])]
    swaps = json.loads(data['N_swaps'])['M5_T_D_G_for_discordant_D_G_Top10']
    return {'D_M5': graph_pool(d['mask5'], triples, 'G-T'),
            'D_M7': graph_pool(d['mask7'], []),
            'N_M5': graph_pool(n['M5'], swaps, 'G-D'),
            'N_M7': graph_pool(n['M7'], [])}


def ambiguity(data, panels, summaries):
    mapping = json.loads(data['Q_map'])
    checks = json.loads(data['Q_checks'])
    actual = json.loads(data['Q_actual'])
    conditions = json.loads(data['Q_B'])
    for name, reference in [('B', 'initial'), ('B_rep', 'replication')]:
        for metric, cells in [('any', summaries[name]['cells_at'][50]),
                              ('all', summaries[name]['all_targets_cells_50'])]:
            b, l, w, z = cells
            s = actual['B'][reference][metric]
            require((b+l, b+w, l, w, b+l+w+z) ==
                    (s['base'], s['alt'], s['losses'], s['wins'], s['n']), 'Q cross-check')

    require(mapping['Compress30']['gap_only'] == 1 and
            checks['Compress15']['minima_executable']['empty different equal'] == ['NC'],
            'Q singleton evidence')
    c15, c30 = [mapping[c]['paired_key'] for c in ('Compress15', 'Compress30')]
    rows_b = panels['B']
    require({r['case'] for r in rows_b if b_rank(r, BASE) is None and b_rank(r, ALT)}
            == {c15, c30}, 'Q gain set')
    out = {}
    for label, omit in [('exclude_only_C30', {c30}), ('exclude_both', {c15, c30})]:
        fixed = read_pairs('B', [r for r in rows_b if r['case'] not in omit])
        c = compact(fixed)
        ref = conditions[label]
        b, l, w, _ = c['cells']
        require((b+l, b+w, len(fixed)) == (ref['base'], ref['alt'], ref['n']), 'Q removal')
        # Different estimand: hold N fixed, allow arbitrary singleton replacements.
        # Unknown positions imply at most 49 slots of gain or loss per case.
        possible = [s['alt'] - s['base'] for s in conditions['two_singletons']
                    if c15 in omit or s['Compress15'] == 'alt']
        saved = sum(c['saved_totals_both_baseOnly_altOnly'])
        out[label] = {'observed_after_removal': c,
                      'instead_keep_n_unknown_labels': {
                          'hit_delta_count_bounds': [min(possible), max(possible)],
                          'outer_saved_mean_bounds': [(saved+d*49*len(omit))/len(rows_b)
                                                      for d in (-1, 1)]}}
    # Under Q's G9 minimal-edit contracts the old adapter is unnecessary.
    require(all(set(choices) <= {'W', 'WT'} for choices in
                checks['G9']['minima_executable'].values()), 'Q G9 contract')
    other = read_pairs('A', [r for r in panels['A'] if r['id'] != 9])
    require(len(other) == 9, 'G9 exclusion')
    out['A_G9_new_only'] = {
        'conditional_on_nine_in_pool': compact(other, 616),
        'all_ten_one_structural_miss': compact(other+[Pair('Gson', None, None, 616)], 616)
    }
    return out


def analyze(data):
    a = json.loads(data['A'])['observations']
    j = rows(data['J'], 'id')
    panels = {'A': a, 'B': rows(data['B'], 'case'), 'B_rep': rows(data['B_rep'], 'case')}
    require(len({r['id'] for r in a}) == len(a) and len(j) == 58, 'panel drift')
    for kind in ('confirmed', 'proposal'):
        panels['J_'+kind] = [r for r in j if r['cohort'] == kind]
    require(list(map(len, panels.values())) == [10, 41, 13, 28, 30], 'panel counts')
    summaries = {key: exact(key, records) for key, records in panels.items()}
    return {'schema': {
        'cells': ['both', 'baseline_only', 'alternative_only', 'neither'],
        'arms': {'A': ['text', 'graph'], 'B_and_J': [BASE, ALT]},
        'q_percent': QUANTILES, 'null_rank_quantile': 'unidentified at cap',
        'saved': 'baseline minus alternative restricted slots',
        'bootstrap': {'draws': DRAWS, 'seed': SEED, 'min_projects': 5,
                      'interval_order': ['saved_mean', 'hit_delta_pp']}},
        'paired': summaries, 'graph_grouped_cap_10': graph(data),
        'Q_sensitivity_cap_50_except_A': ambiguity(data, panels, summaries)}


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [rounded(v) for v in value]
    return round(value, 6) if isinstance(value, float) else value


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--git', action='store_true', help='use pinned Git objects instead of HTTPS')
    args = parser.parse_args()
    print(json.dumps(rounded(analyze(load(args.git))), indent=2, allow_nan=False))
