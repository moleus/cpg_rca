"""Retrospective error audit on locked public outcomes. No training or reranking."""
import argparse
from collections import Counter
import csv
from io import StringIO
import json
from pathlib import Path
import re

from inputs import HERE, SOURCES, read

BASE, PRIMARY = 'BM25', 'CF_anchor_cap'
ARMS = (BASE, 'CF', 'CF_cap', 'CF_anchor', PRIMARY)
ANCHORS = {'stack', 'symbol', 'file_line', 'diagnostic'}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def stage(present, hit):
    """The universe is the shared input to a ranker, before any top-k cut."""
    if hit:
        check(present is not False, 'hit on an absent target')
        return 'hit'
    if present is None:
        return 'unknown'
    return 'ranking_failure' if present else 'universe_absent'


def matrix(cohort, k, subset, base, alt, n, covered, both, base_only, alt_only):
    # All successes are covered. Only the joint miss cell contains absent targets.
    absent = n - covered
    joint_rank = covered - both - base_only - alt_only
    check(min(both, base_only, alt_only, joint_rank, absent) >= 0, 'inconsistent cells')
    return dict(cohort=cohort, k=k, subset=subset, baseline=base, alternative=alt,
                n=n, both_hit=both, baseline_only=base_only, alternative_only=alt_only,
                both_miss_covered=joint_rank, both_miss_absent=absent,
                baseline_ranking_miss=joint_rank + alt_only,
                alternative_ranking_miss=joint_rank + base_only)


def pair(rows, cohort, k, subset, base, alt):
    counts = Counter((r[base] <= k, r[alt] <= k) for r in rows)
    # A and B mapping explicitly requires a target in the full index.
    return matrix(cohort, k, subset, base, alt, len(rows), len(rows),
                  counts[True, True], counts[True, False], counts[False, True])


def case(cohort, key, project, query, flags, base, alt, edges):
    return dict(cohort=cohort, case=key, project=project, query_evidence=query,
                label_review='|'.join(flags) or 'none_flagged',
                baseline_rank=base,
                alternative_rank=alt,
                baseline_10=stage(True, base != '>50' and base <= 10),
                alternative_10=stage(True, alt != '>50' and alt <= 10),
                baseline_50='', alternative_50='', set_50_changed='', gate_arm='',
                gated_rank='', all_arms_miss_50='',
                edge_missing=edges, edge_false=edges, query_insufficient='unknown',
                label_ambiguous='unknown')


def strata(rows, cohort, k, base, alt):
    yield pair(rows, cohort, k, 'all', base, alt)
    for field in ('query_evidence', 'label_review'):
        for value in sorted({r[field] for r in rows}):
            yield pair([r for r in rows if r[field] == value], cohort, k,
                       field + '=' + value, base, alt)


def archive(data, cases, tables):
    a = json.loads(data['A/results.json'])
    seal = json.loads(data['A/SEAL.json'])
    hashes = SOURCES['A']['sha256']
    check(a['seal_sha256'] == hashes['SEAL.json'], 'seal reference')
    for f in ('Index.java', 'predict.py', 'PROTOCOL.md'):
        check(seal[f] == hashes[f], 'A protocol or predictor')
    obs = a['observations']
    check(sorted(r['id'] for r in obs) == list(range(1, 11)), 'A case IDs')
    check(a['coverage']['strict']['count'] == sum(r['strict'] == 'failure_matched'
                                                for r in obs) == 0, 'A historical')
    for r in obs:
        check(0 < r['targets'] <= r['pool'] and
              all(1 <= r[c] <= r['pool'] for c in ('text', 'graph')), 'A coverage')
        query = 'production_frame' if r['prod_frames'] else 'no_production_frame'
        flags = ['multi'] if r['targets'] > 1 else []
        if not r['blobs_ok']:
            flags.append('blob_warning')
        row = case('A_archive', r['id'], 'Gson', query, flags, r['text'], r['graph'], 'unknown')
        cases.append(row)
        r.update(row)
    cross = list(strata(obs, 'A_archive', 10, 'text', 'graph'))
    published = a['paired']['archive']['10']
    for key, reported in [('both_hit', 'both'), ('baseline_only', 'text_only'),
                          ('alternative_only', 'graph_only'), ('both_miss_covered', 'neither')]:
        check(cross[0][key] == published[reported], 'A pair reconciliation')
    tables.extend(cross)
    misses = [r for r in obs if r['graph'] > 10]
    return dict(historical_n=0, graph_miss=len(misses),
                worse_rank_on_graph_miss=sum(r['graph'] > r['text'] for r in misses),
                no_production_frame_on_graph_miss=sum(not r['prod_frames'] for r in misses),
                label_flag_on_graph_miss=sum(r['label_review'] != 'none_flagged' for r in misses))


def route(signals):
    # This gate only receives pre-fix match types. No rank or label input.
    return PRIMARY if ANCHORS.intersection(signals) else BASE


def b_rows(text):
    rows = []
    for r in csv.DictReader(StringIO(text)):
        signals = set(filter(None, r['signals'].split('|')))
        gate = route(signals)
        check(int(gate == PRIMARY) == int(r['anchors']), 'B anchor agreement')
        r['gate'] = gate
        n = int(r['n_gold'])
        check(0 < n <= int(r['n_methods']) and int(r['n_methods']) >= 50, 'B universe')
        for arm in ARMS:
            rank = int(r[arm + '_first'])
            targets = int(r[arm + '_targets'])
            check(1 <= rank <= 51 and 0 <= targets <= n and
                  (rank <= 50) == bool(targets) and
                  targets + int(r[arm + '_false']) == 50, 'B rank and budget')
            check(int(r[arm + '_added']) == int(r[arm + '_added_true']) +
                  int(r[arm + '_added_false']), 'B additions')
            r[arm] = rank  # 51 is a right-censoring code, only compare to k <= 50.
        r['gated'] = r[gate]
        rows.append(r)
    return rows


def intervention(rows, arm):
    def total(field):
        return sum(int(r[(r['gate'] if arm == 'gated' else arm) + '_' + field]) for r in rows)

    return dict(at10=sum(r[arm] <= 10 for r in rows), at50=sum(r[arm] <= 50 for r in rows),
                top10_sets_changed=total('top10_changed'), added_50=total('added'),
                added_unlabeled_50=total('added_false'), lost_labeled_50=total('lost_true'))


def commons(data, cohort, prefix, cases, tables):
    rows = b_rows(data[prefix + 'paired.csv'])
    cov = json.loads(data[prefix + 'coverage.json'])
    run = json.loads(data[prefix + 'runtime.json'])
    check(SOURCES['B']['sha256']['PROTOCOL.md'] == cov['inputs']['protocol_sha256'], 'B lock')
    check(len(rows) == cov['eligible'] == len({r['case'] for r in rows}), 'B cases')
    check(sum(int(r['n_gold']) for r in rows) == cov['per_issue']['n_gold']['sum'], 'B mapping')
    check(sum(r['gate'] == PRIMARY for r in rows) == cov['n_anchor'], 'B anchors')
    check(sum(cov['status'].values()) == cov['selected'], 'B exclusions')
    rejected = {key: n for key, n in cov['status'].items() if key.startswith('label_')}
    check(sum(rejected.values()) + len(rows) == run['n_ranked'], 'B viability')
    for r in rows:
        query = 'anchor' if r['gate'] == PRIMARY else ('weak_reference' if r['signals'] else 'none_matched')
        flags = ['multi'] if int(r['n_gold']) > 1 else []
        if int(r['has_gap']):
            flags.append('gap')
        row = case(cohort, r['case'], r['project'], query, flags,
                   *[r[a] if r[a] <= 50 else '>50' for a in (BASE, PRIMARY)], 'n/a')
        row.update(baseline_50=stage(True, r[BASE] <= 50),
                   alternative_50=stage(True, r[PRIMARY] <= 50),
                   set_50_changed=int(int(r[PRIMARY + '_added']) > 0), gate_arm=r['gate'],
                   gated_rank=r['gated'] if r['gated'] <= 50 else '>50',
                   all_arms_miss_50=int(all(r[a] > 50 for a in ARMS)))
        r.update(row)
        cases.append(row)
    for k in (10, 50):
        tables.extend(strata(rows, cohort, k, BASE, PRIMARY))
        tables.append(pair(rows, cohort, k, 'all', PRIMARY, 'gated'))
        tables.append(pair(rows, cohort, k, 'all', PRIMARY, 'CF_anchor'))
    misses = [r for r in rows if r[PRIMARY] > 50]
    return dict(selected=cov['selected'], ranked=run['n_ranked'], eligible=len(rows),
                excluded_at_labeling=rejected, snapshot_before_report=cov['n_early'],
                blind_digest_reported=run['blind_sha256'], data_digest_reported=cov['data_hash'],
                primary_miss_10_in_11_to_50=sum(10 < r[PRIMARY] <= 50 for r in rows),
                primary_miss_50=len(misses),
                same_set_as_baseline_on_miss_50=sum(not r['set_50_changed'] for r in misses),
                no_arm_hits_on_miss_50=sum(r['all_arms_miss_50'] for r in misses),
                unchanged_and_no_arm_hits_50=sum(not r['set_50_changed'] and r['all_arms_miss_50']
                                                 for r in misses),
                anchor_on_miss_50=sum(r['gate'] == PRIMARY for r in misses),
                label_flag_on_miss_50=sum(r['label_review'] != 'none_flagged' for r in misses),
                policies={a: intervention(rows, a) for a in (BASE, PRIMARY, 'gated', 'CF_anchor')})


def d_matrix(cohort, subset, n, covered, hits, pair_counts, base='T', alt='G'):
    row = matrix(cohort, 10, subset, base, alt, n, covered, pair_counts['both'],
                 pair_counts['loss'], pair_counts['win'])
    check(hits[base] == row['both_hit'] + row['baseline_only'] and
          hits[alt] == row['both_hit'] + row['alternative_only'] and
          pair_counts['neither'] == row['both_miss_covered'] + row['both_miss_absent'],
          'D paired margins')
    return row


def three_way(end, missing, readme):
    """Infer counts only for M5. T/D/G are hit flags, e.g. 110 means a proximity loss."""
    triples = [tuple(map(int, x)) for x in re.findall(r'(\d+)→(\d+)→(\d+)', readme)]
    tests = end['tests']
    tg = tests['G-T']
    check(all((t <= 10) != (g <= 10) for t, d, g in triples) and
          sum(t <= 10 for t, d, g in triples) == tg['loss'] and
          sum(g <= 10 for t, d, g in triples) == tg['win'], 'M5 reversals')
    cells = Counter(''.join('1' if v <= 10 else '0' for v in x) for x in triples)
    cells['111'] = tests['D-T']['both'] - cells['110']
    cells['101'] = tg['both'] - cells['111']
    cells['010'] = end['D'] - cells['110'] - cells['111'] - cells['011']
    cells['000'] = end['n'] - sum(cells.values())
    check(min(cells.values()) >= 0 and cells['000'] >= missing, 'M5 impossible cell')
    for i, j, name in [(0, 1, 'D-T'), (0, 2, 'G-T'), (1, 2, 'G-D')]:
        for bits, key in [('11', 'both'), ('10', 'loss'), ('01', 'win'), ('00', 'neither')]:
            check(sum(n for flags, n in cells.items() if flags[i] + flags[j] == bits)
                  == tests[name][key], 'M5 three-way reconciliation')
    cells['000'] -= missing
    return {f'{i:03b}': cells[f'{i:03b}'] for i in range(8)}


def calcite(data, tables):
    src = json.loads(data['D/results/summary.json'])
    report = dict(per_case_rows=0, prediction_digest_reported=src['locks']['real_pred'])
    for mask in ('mask5', 'mask7'):
        cohort, block = 'D_' + mask, src[mask]
        end, = [e for e in block['endpoints'] if e['k'] == 10]
        err, pairs = block['errors'], end['tests']
        covered, missing = err['coverage'], err['missing']
        check(covered + missing == end['n'] == 31, 'D coverage')
        for base, alt in [('T', 'G'), ('D', 'G'), ('T', 'D')]:
            tables.append(d_matrix(cohort, 'all', 31, covered, end, pairs[alt + '-' + base], base, alt))
        check(sum(f['eligible'] for f in block['folds'].values()) == covered, 'D fold coverage')
        for fold, f in block['folds'].items():
            tables.append(d_matrix(cohort, fold, f['n'], f['eligible'], f, f['paired']))
        far = err['covered_none_within_two']
        far_miss = err['covered_none_within_two_G_miss']
        far_loss = err['lost_T_hits_outside_two']
        near_miss = err['covered_G_miss'] - far_miss
        near_loss = pairs['G-T']['loss'] - far_loss
        check(err['covered_G_miss'] == covered - end['G'] and
              0 <= far_loss <= far_miss <= far <= covered and
              0 <= near_loss <= near_miss <= covered - far, 'D reach')
        report[mask] = dict(candidate_instances=err['candidates'], absent=missing,
                            no_anchor_all=err['no_anchor'], covered=covered,
                            G_miss_covered=err['covered_G_miss'],
                            G_miss_no_target_within_two=far_miss,
                            G_miss_target_within_two=near_miss,
                            TG_joint_miss_covered_no_target_within_two=far_miss - far_loss,
                            TG_joint_miss_covered_target_within_two=near_miss - near_loss,
                            isolated_only_among_covered=err['all_targets_isolated'])
        if mask == 'mask5':
            report['M5_covered_TDG_hit_bits'] = three_way(end, missing, data['D/README.md'])
    # M5 is a subset of M7. Bound how many newly covered reports G could hit.
    bounds = {}
    for fold, f5 in src['mask5']['folds'].items():
        f7 = src['mask7']['folds'][fold]
        added = f7['eligible'] - f5['eligible']
        check(added >= 0 and f7['n'] == f5['n'], 'D nested masks')
        bounds[fold] = dict(newly_covered=added, lower=max(0, f7['G'] - f5['eligible']),
                            upper=min(added, f7['G']))
    report['M7_G_hits_on_newly_covered_bounds'] = bounds
    # Among covered T/G double misses, only D-only hits need subtracting.
    # Their intersection with 'near' was not reported. Use bounds, not imputed rows.
    near_joint = report['mask5']['TG_joint_miss_covered_target_within_two']
    cells = report['M5_covered_TDG_hit_bits']
    check(cells['000'] + cells['010'] == near_joint +
          report['mask5']['TG_joint_miss_covered_no_target_within_two'], 'M5 overlap')
    report['M5_covered_all_three_miss_target_within_two_bounds'] = dict(
        lower=max(0, near_joint - cells['010']), upper=min(near_joint, cells['000']))
    return report


def analyze(data):
    cases, tables = [], []
    report = dict(data='actual', synthetic_rows_used=0, inter_rater_agreement='unknown',
                  A_archive=archive(data, cases, tables))
    for cohort, folder in [('B_initial', ''), ('B_replication', 'replication/')]:
        report[cohort] = commons(data, cohort, 'B/results/' + folder, cases, tables)
    check(len({r['case'] for r in cases}) == len(cases) == 64, 'public row count')
    report['D'] = calcite(data, tables)
    return cases, tables, report


def save(out, result):
    cases, tables, report = result
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in [('cases.csv', cases), ('cross.csv', tables)]:
        with (out / name).open('w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
    (out / 'audit.json').write_text(json.dumps(report, indent=2, sort_keys=True) + '\n',
                                    encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cache', type=Path)
    parser.add_argument('--out', type=Path, default=HERE / 'results')
    args = parser.parse_args()
    save(args.out, analyze(read(args.cache)))
