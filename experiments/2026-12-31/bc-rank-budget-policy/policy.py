"""Recompute the aggregate BC decision tables from pinned Git objects."""
import argparse
import csv
import hashlib
import io
from collections import defaultdict

import numpy as np

from grouped import calibrate, describe, nested
from inputs import ARMS, HERE, read_inputs, require, unpack

BUDGETS = (1, 3, 5, 10, 20, 50)
PRICES = (0, 5, 20, 50, 100)
PRIMARY = 20
POLICIES = ('flat', 'full', 'gate')
PAIRS = (('flat', 'full'), ('flat', 'gate'), ('full', 'gate'))


def score(r, b):
    hit = ((r > 0) & (r <= b)).astype(int)
    return hit, np.where(hit, r, b)


def loss(h, c, price=PRIMARY):
    return c + price * (1 - h)


def totals(r, b, use_full):
    h, c = score(r, b)
    return dict(n=len(h), use_full=use_full.sum(), hits=h.sum(), hit_pct=100*h.mean(),
                blank=(r == 0).sum(), beyond_budget=(r > b).sum(),
                paid_blank=b*(r == 0).sum(), paid_beyond=b*(r > b).sum(),
                paid_hits=c[h == 1].sum(), paid=c.sum(), mean_paid=c.mean(),
                mean_loss20=loss(h, c).mean())


def paired(out, tag, base, alt, scores, use, groups):
    ha, ca = scores[base]
    hb, cb = scores[alt]
    dh, dc = hb - ha, cb - ca
    dq = use[alt] - use[base]
    metrics = dict(hit_pp=100*dh, paid=dc)
    metrics.update({f'loss{m}': dc - m*dh for m in PRICES if m})
    for split, labels in groups.items():
        for stats in describe(labels, metrics):
            out['paired'].append(dict(**tag, base=base, other=alt, split=split, n=len(dh),
                                      wins=(dh > 0).sum(), losses=(dh < 0).sum(),
                                      extra_full=dq.sum() if alt in POLICIES else '', **stats))
    if alt in POLICIES and dq.sum():
        for m in PRICES:
            dl = dc - m * dh
            # At the boundary the mean of dl + q*dq is zero.
            out['compute'].append(dict(**tag, base=base, other=alt, miss_price=m,
                                       loss_delta=dl.mean(), extra_full=dq.sum(),
                                       q_boundary=-dl.sum()/dq.sum(),
                                       other_wins_if='below' if dq.sum() > 0 else 'above'))


def oof(out, tag, labels, seen, scores, ranks):
    rows = list(calibrate(labels, seen, {p: scores[p][0] for p in POLICIES}))
    out['heldout'].extend({**tag, **r} for r in rows)
    for p in POLICIES:
        sub = [r for r in rows if r['policy'] == p]
        n, pred, actual, dp, da, br, ref = (np.array([r[k] for r in sub]) for k in (
            'n', 'pred_pct', 'actual_pct', 'pred_vs_flat_pp', 'actual_vs_flat_pp',
            'brier', 'marginal_brier'))
        out['calibration'].append(dict(
            **tag, policy=p, groups=len(n), pred_pct=np.average(pred, weights=n),
            actual_pct=np.average(actual, weights=n), macro_mae_pp=np.mean(abs(pred-actual)),
            weighted_mae_pp=np.average(abs(pred-actual), weights=n),
            brier=np.average(br, weights=n), marginal_brier=np.average(ref, weights=n),
            predicted_gain_pp=np.average(dp, weights=n), actual_gain_pp=np.average(da, weights=n),
            gain_macro_mae_pp=np.mean(abs(dp-da)),
            gain_weighted_mae_pp=np.average(abs(dp-da), weights=n), opposite_sign=(dp*da < 0).sum(),
            actual_neutral=(da == 0).sum(), predicted_neutral=(dp == 0).sum()))
    lf, lg = (loss(*scores[p]) for p in ('flat', 'full'))
    choice, folds = nested(labels, seen, lf, lg)
    rn = np.where(choice, ranks['full'], ranks['flat'])
    hn, cn = score(rn, tag['budget'])
    ln = loss(hn, cn)
    d = {p: ln - loss(*scores[p]) for p in POLICIES}
    actions = np.zeros(4, int)
    for fold in folds:
        actions[2 * fold['full_unobserved'] + fold['full_observed']] += 1
        mask = labels == fold['group']
        out['selection'].append(dict(**tag, **fold, hits=hn[mask].sum(), paid=cn[mask].sum(),
                                     **{'loss20_vs_' + p: d[p][mask].mean() for p in POLICIES}))
    out['nested'].append(dict(
        **tag, groups=len(folds), flat_groups=actions[0], gate_groups=actions[1],
        reverse_groups=actions[2], full_groups=actions[3], **totals(rn, tag['budget'], choice),
        **{'loss20_vs_' + p: d[p].mean() for p in POLICIES}))


def extend(out, tag, r, policy, prev, b, groups):
    """Exploratory marginal cost of extending the same ranking by one budget step."""
    h0, c0 = score(r, prev)
    h, c = score(r, b)
    added, extra = h - h0, c - c0
    for split, labels in groups.items():
        for stats in describe(labels, dict(hit_pp=100*added, paid=extra, loss20=extra-20*added)):
            out['extensions'].append(dict(**tag, policy=policy, previous=prev, split=split,
                                          new_hits=added.sum(), extra_paid=extra.sum(),
                                          break_even_miss_price=extra.sum()/added.sum()
                                          if added.sum() else '', **stats))


def analyse(raw, seen, groups):
    out = defaultdict(list)
    all_rows = np.ones_like(seen)
    scopes = dict(all=all_rows, observed=seen, unobserved=~seen, available=raw['flat'] > 0)
    use = dict(flat=np.zeros(len(seen), int), full=np.ones(len(seen), int), gate=seen.astype(int))
    for mode in ('beyond', 'prose'):
        flat, full = (raw[p] for p in ARMS[mode])
        ranks = dict(flat=flat, full=full, gate=np.where(seen, full, flat))
        if mode == 'beyond':
            for p in ARMS['control']:
                ranks[p] = raw[p]
                use[p] = use['full']
        for i, b in enumerate(BUDGETS):
            scores = {p: score(r, b) for p, r in ranks.items()}
            for scope, mask in scopes.items():
                tag = dict(mode=mode, budget=b, scope=scope)
                policies = list(ranks) if scope == 'all' else POLICIES
                for p in policies:
                    out['budgets'].append(dict(**tag, policy=p,
                                               **totals(ranks[p][mask], b, use[p][mask])))
                pairs = list(PAIRS) if scope in ('all', 'available') else [('flat', 'full')]
                if mode == 'beyond' and scope == 'all':
                    pairs.extend(('flat', p) for p in ARMS['control'])
                subset = {p: (scores[p][0][mask], scores[p][1][mask]) for p in policies}
                for a, z in pairs:
                    paired(out, tag, a, z, subset, {p: use[p][mask] for p in policies},
                           {split: labels[mask] for split, labels in groups.items()})
            tag = dict(mode=mode, budget=b)
            for split, labels in groups.items():
                oof(out, dict(**tag, split=split), labels, seen, scores, ranks)
            if i:
                for p in POLICIES:
                    extend(out, tag, ranks[p], p, BUDGETS[i-1], b, groups)
    return out


def encode(rows):
    buf = io.StringIO()
    w = csv.DictWriter(buf, list(rows[0]), lineterminator='\n')
    w.writeheader()
    for row in rows:
        w.writerow({k: format(v, '.10g') if isinstance(v, (float, np.floating)) else v
                    for k, v in row.items()})
    return buf.getvalue().encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='verify results byte for byte')
    args = parser.parse_args()
    outputs = analyse(*unpack(read_inputs()))
    for name in sorted(outputs):
        payload = encode(outputs[name])
        path = HERE / (name + '.csv')
        if args.check:
            require(path.read_bytes() == payload, 'Result mismatch: ' + path.name)
        else:
            path.write_bytes(payload)
        print(hashlib.sha256(payload).hexdigest(), path.name)


if __name__ == '__main__':
    main()
