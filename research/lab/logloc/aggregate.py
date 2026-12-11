"""Aggregate shard records into tables. Usage: python -m research.lab.logloc.aggregate RECORD_DIR OUT_DIR"""
import csv
import glob
import json
import os
import sys
from collections import Counter, defaultdict

import numpy as np

CONDS = ['logs', 'logs+issue', 'issue']
BASE = ['random', 'frame_order', 'log_site', 'bm25', 'symbol_mention', 'fused_text', 'fused_nongraph', 'ctl_popularity',
        'ctl_size', 'sym_text', 'g_nbhd_text', 'g_callers', 'g_callees', 'g_between', 'g_ppr_text_u', 'g_ppr_sites_u', 'g_ppr_fused_u',
        'g_ppr_fused_d', 'g_ppr_fused_r', 'g_rerank']
CTL_FOR = ['g_nbhd_text', 'g_callers', 'g_callees', 'g_between', 'g_ppr_sites_u', 'g_ppr_fused_u', 'g_rerank']
MET = ['top1', 'top3', 'top5', 'top10', 'mrr', 'rank', 'f_top1', 'f_top3', 'f_top5', 'f_top10', 'f_mrr', 'f_rank']
NB = 1000
rng = np.random.default_rng(12345)


def load(d):
    recs = []
    for p in sorted(glob.glob(os.path.join(d, '**', 'records-*.jsonl'), recursive=True)):
        for l in open(p):
            if l.strip():
                recs.append(json.loads(l))
    return recs


def vec(rec, cond, m):
    if m == 'random':
        return np.array(rec['random']['func'] + rec['random']['file'], dtype=float)
    if '+' in m and m.endswith(('@rw', '@rl')):
        pass
    r = rec['res'][cond]
    if m.endswith('@rw') or m.endswith('@rl'):
        b, k = m.split('@')
        vs = [vec(rec, cond, f'{b}@{k}{i}') for i in (1, 2, 3)]
        return np.mean(vs, axis=0)
    x = r[m]
    return np.array(x['f'] + x['F'], dtype=float)


def boot_ci(x, idx):
    means = x[idx].mean(axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def strata_of(rec):
    s = {'ALL': True}
    s['cls=' + rec['cls']] = True
    s['source=' + rec['source']] = True
    s['traceback=' + ('yes' if rec['n_frames_mapped'] > 0 else 'no')] = True
    return s


def main(rd, od):
    os.makedirs(od, exist_ok=True)
    recs = load(rd)
    errors = [r for r in recs if 'error' in r]
    skipped = [r for r in recs if 'skipped' in r]
    ok = [r for r in recs if 'res' in r]
    out = {'n_records': len(recs), 'n_error': len(errors), 'n_skipped': len(skipped), 'n_ok': len(ok),
           'errors': [(r['id'], r['error']) for r in errors][:60], 'skipped': [r['id'] for r in skipped]}
    subsets = {'issues_all': [r for r in ok if r['kind'] == 'issue'],
               'issues_eval': [r for r in ok if r['kind'] == 'issue' and r['partition'] == 'evaluation'],
               'airflow_all': [r for r in ok if r['kind'] == 'desc'],
               'airflow_eval': [r for r in ok if r['kind'] == 'desc' and r['partition'] == 'evaluation']}
    # ----- step 1: distance table and descriptive statistics
    step1 = {}
    for name, rs in subsets.items():
        c = Counter(r['cls'] for r in rs)
        d1 = Counter(r['dir'] for r in rs if r['cls'] == 'd_1hop')
        n = len(rs)
        step1[name] = dict(
            n=n, classes=dict(sorted(c.items())), d1_direction=dict(d1),
            with_traceback=sum(1 for r in rs if r['has_traceback']),
            with_mapped_frame=sum(1 for r in rs if r['n_frames_mapped'] > 0),
            with_evidence_lines=sum(1 for r in rs if r['n_evidence_lines'] > 0),
            with_matched_site=sum(1 for r in rs if r['n_sites_matched'] > 0),
            label_has_log_call=sum(1 for r in rs if r['label_has_log_call']),
            label_has_message_site=sum(1 for r in rs if r['label_has_site']),
            label_in_frame_file=sum(1 for r in rs if r['label_in_frame_file']),
            median_N=float(np.median([r['N'] for r in rs])) if rs else None,
            unresolved_labels=sum(r['n_unresolved'] for r in rs), total_labels=sum(r['n_labels'] for r in rs))
    out['step1'] = step1
    # ----- step 2: metrics
    rows = []
    paired = []
    for sname, rs in subsets.items():
        if not rs:
            continue
        strata = defaultdict(list)
        for r in rs:
            for k in strata_of(r):
                strata[k].append(r)
        for k in sorted(strata):
            group = strata[k]
            n = len(group)
            if n < 3 and k != 'ALL':
                continue
            idx = rng.integers(0, n, size=(NB, n))
            for cond in CONDS:
                cache = {}

                def V(m):
                    if (m) not in cache:
                        cache[m] = np.array([vec(r, cond, m) for r in group])
                    return cache[m]
                names = list(BASE)
                for m in CTL_FOR:
                    names += [m + '@rw', m + '@rl']
                for m in names:
                    X = V(m)
                    row = dict(subset=sname, stratum=k, cond=cond, method=m, n=n)
                    for j, mn in enumerate(MET):
                        row[mn] = float(X[:, j].mean())
                    for j, mn in ((0, 'top1'), (1, 'top3'), (4, 'mrr')):
                        lo, hi = boot_ci(X[:, j], idx)
                        row[mn + '_lo'], row[mn + '_hi'] = lo, hi
                    rows.append(row)
                # paired differences
                refs = ['fused_nongraph', 'fused_text', 'sym_text']
                for m in ['frame_order', 'log_site', 'sym_text', 'g_nbhd_text', 'g_callers', 'g_callees', 'g_between', 'g_ppr_text_u', 'g_ppr_sites_u',
                          'g_ppr_fused_u', 'g_ppr_fused_d', 'g_ppr_fused_r', 'g_rerank']:
                    cmp = []
                    if m in CTL_FOR:
                        cmp += [m + '@rw', m + '@rl']
                    cmp += refs
                    for ref in cmp:
                        if ref == m:
                            continue
                        D = V(m) - V(ref)
                        row = dict(subset=sname, stratum=k, cond=cond, method=m, ref=ref, n=n)
                        for j, mn in ((0, 'top1'), (1, 'top3'), (4, 'mrr'), (6, 'f_top1')):
                            row['d_' + mn] = float(D[:, j].mean())
                            lo, hi = boot_ci(D[:, j], idx)
                            row['d_' + mn + '_lo'], row['d_' + mn + '_hi'] = lo, hi
                        rk = D[:, 5]
                        row['helped'] = int((rk < -0.5).sum())
                        row['hurt'] = int((rk > 0.5).sum())
                        paired.append(row)
    out['n_rows'] = len(rows)
    json.dump(out, open(os.path.join(od, 'summary.json'), 'w'), indent=1)
    for fn, data in (('metrics.csv', rows), ('paired.csv', paired)):
        if data:
            with open(os.path.join(od, fn), 'w', newline='') as f:
                w = csv.DictWriter(f, fieldnames=list(data[0].keys()))
                w.writeheader()
                w.writerows(data)
    write_md(od, out, rows, paired)


def fmt(r, k):
    return f"{r[k]:.3f} [{r[k + '_lo']:.2f},{r[k + '_hi']:.2f}]"


def write_md(od, out, rows, paired):
    L = []
    L.append(f"records {out['n_records']}, ok {out['n_ok']}, errors {out['n_error']}, skipped {out['n_skipped']}\n")
    L.append('## Step 1: distance of the labelled function from the symptom site\n')
    for name, s in out['step1'].items():
        L.append(f"### {name} (n={s['n']})\n")
        n = max(s['n'], 1)
        for k, v in s['classes'].items():
            L.append(f"- {k}: {v} ({100 * v / n:.1f}%)")
        L.append(f"- d_1hop direction: {s['d1_direction']}")
        for k in ('with_traceback', 'with_mapped_frame', 'with_evidence_lines', 'with_matched_site', 'label_has_log_call',
                  'label_has_message_site', 'label_in_frame_file'):
            L.append(f"- {k}: {s[k]}")
        L.append(f"- unresolved labels: {s['unresolved_labels']} of {s['total_labels']}; median functions per repo: {s['median_N']}\n")
    sel = ['random', 'frame_order', 'log_site', 'bm25', 'symbol_mention', 'fused_text', 'fused_nongraph', 'ctl_popularity', 'sym_text', 'g_nbhd_text', 'g_nbhd_text@rw', 'g_nbhd_text@rl',
           'g_callers', 'g_callees', 'g_between', 'g_ppr_sites_u', 'g_ppr_fused_u', 'g_ppr_fused_u@rw', 'g_ppr_fused_u@rl', 'g_rerank',
           'g_rerank@rw', 'g_rerank@rl']
    for sname in ('issues_all', 'issues_eval', 'airflow_all'):
        for cond in CONDS:
            L.append(f"## Results: subset {sname}, condition {cond}: Top1 / Top3 / MRR (95% bootstrap CI), function level\n")
            sub = [r for r in rows if r['subset'] == sname and r['cond'] == cond]
            strata = sorted(set(r['stratum'] for r in sub), key=lambda x: (x != 'ALL', x))
            for st in strata:
                rs = {r['method']: r for r in sub if r['stratum'] == st}
                if not rs:
                    continue
                L.append(f"**{st}** (n={next(iter(rs.values()))['n']})\n")
                L.append('| method | Top1 | Top3 | Top5 | Top10 | MRR | file Top1 | file Top3 |')
                L.append('|---|---|---|---|---|---|---|---|')
                for m in sel:
                    r = rs.get(m)
                    if r:
                        L.append(f"| {m} | {fmt(r, 'top1')} | {fmt(r, 'top3')} | {r['top5']:.3f} | {r['top10']:.3f} | {fmt(r, 'mrr')} | {r['f_top1']:.3f} | {r['f_top3']:.3f} |")
                L.append('')
    L.append('## Paired differences (method minus reference), Top1, Top3, MRR; helped/hurt by expected rank\n')
    for r in paired:
        if r['stratum'] == 'ALL' and r['subset'] in ('issues_all', 'airflow_all') and r['method'] in ('g_nbhd_text', 'g_ppr_fused_u', 'g_rerank', 'g_callers', 'g_callees', 'g_between', 'g_ppr_sites_u'):
            L.append(f"- {r['subset']} {r['cond']} {r['method']} - {r['ref']} (n={r['n']}): dTop1 {r['d_top1']:+.3f} [{r['d_top1_lo']:+.3f},{r['d_top1_hi']:+.3f}], dTop3 {r['d_top3']:+.3f} [{r['d_top3_lo']:+.3f},{r['d_top3_hi']:+.3f}], dMRR {r['d_mrr']:+.3f} [{r['d_mrr_lo']:+.3f},{r['d_mrr_hi']:+.3f}], helped {r['helped']} hurt {r['hurt']}")
    open(os.path.join(od, 'tables.md'), 'w').write('\n'.join(L))


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
