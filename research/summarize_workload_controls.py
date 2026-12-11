"""Verify legacy output and describe uncertainty across recorded fault families."""
import argparse
from collections import Counter, defaultdict
from hashlib import file_digest
import json
import math
from pathlib import Path
import random

import pyarrow.parquet as pq

LEGACY_METHODS = ('logs', 'rpc', 'sequence_cpg', 'combined', 'combined_no_cpg',
                  'combined_shuffled_cpg', 'matched_log_nodes')
METRICS = ('top1', 'top3', 'mrr')
BOOTSTRAP_RESAMPLES = 2000
PINNED_REVISION = '8b6c06a7a15bcecdbf70b611a13b789c5925dc17'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def indexed(rows, key, label):
    output = {}
    for row in rows:
        value = key(row)
        require(value not in output, f'Duplicate {label}: {value!r}')
        output[value] = row
    return output


def run_key(row):
    return row['scenario'], row['level'], row['seed']


def exact_json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def validate_legacy(before, after):
    require(before['dataset'] == after['dataset'], 'Dataset mismatch')
    for key in ('block_seconds', 'levels', 'seeds'):
        require(exact_json(before[key]) == exact_json(after[key]), f'Metadata mismatch: {key}')
    old = indexed(before['cases'], lambda row:row['id'], 'old case')
    new = indexed(after['cases'], lambda row:row['id'], 'new case')
    require(old.keys() == new.keys(), 'Case IDs differ between the two reports')
    counts = Counter(cases=len(old))
    for case_id in sorted(old):
        require(old[case_id]['gold'] == new[case_id]['gold'], f'Gold label changed: {case_id}')
        old_runs = indexed(old[case_id]['runs'], run_key, f'old run in {case_id}')
        new_runs = indexed(new[case_id]['runs'], run_key, f'new run in {case_id}')
        require(old_runs.keys() == new_runs.keys(), f'Run keys differ: {case_id}')
        for key, row in old_runs.items():
            counts['runs'] += 1
            require(set(row['rank']) == set(LEGACY_METHODS),
                    f'Unexpected legacy methods: {case_id} {key}')
            for method in LEGACY_METHODS:
                require(method in new_runs[key]['rank'], f'Missing method: {method}')
                require(exact_json(row['rank'][method]) == exact_json(new_runs[key]['rank'][method]),
                        f'Legacy value changed: {case_id} {key} {method}')
                counts['legacy_cells'] += 1
                counts['healthy_activation_cells' if key[0] == 'healthy_only' else 'rank_cells'] += 1
    return dict(status='EXACT_MATCH', **counts)


def read_families(path, after):
    fields = ['case','dataset','root_cause_service','fault','repetition']
    rows = pq.read_table(path, columns=fields).to_pylist()
    rows = [row for row in rows if row['dataset'] == after['dataset']]
    manifest = indexed(rows, lambda row:row['case'], 'manifest case')
    case_ids = {row['id'] for row in after['cases']}
    require(set(manifest) == case_ids, 'Report case IDs do not match the complete manifest dataset')
    families = defaultdict(list)
    case_family = {}
    for case in after['cases']:
        row = manifest[case['id']]
        require(all(row[field] is not None for field in fields), f'Incomplete manifest row: {case["id"]}')
        require(row['root_cause_service'] == case['gold'], f'Manifest label mismatch: {case["id"]}')
        key = row['dataset'], row['root_cause_service'], row['fault']
        families[key].append(row)
        case_family[row['case']] = key
    descriptions = []
    for key, members in sorted(families.items()):
        repetitions = sorted(row['repetition'] for row in members)
        require(len(set(repetitions)) == len(repetitions), f'Duplicate repetition in {key}')
        descriptions.append(dict(family=list(key), cases=len(members), repetitions=repetitions))
    check_pinned = after.get('data_revision') == PINNED_REVISION and after['dataset'] in ('RE2-OB','RE3-OB')
    three_repeats = all(row['repetitions'] == [1,2,3] for row in descriptions)
    if check_pinned:
        require(three_repeats, 'The pinned dataset does not have repetitions 1, 2, 3 in every family')
    info = dict(group_fields=['dataset','root_cause_service','fault'],
        repetition_field='repetition', cases=len(manifest), families=len(families),
        family_size_distribution=dict(sorted(Counter(str(len(v)) for v in families.values()).items())),
        repetition_distribution=dict(sorted(Counter(str(r['repetition']) for r in rows).items())),
        checked_pinned_three_repeats=check_pinned, all_families_have_repetitions_1_2_3=three_repeats,
        case_counts_by_service=dict(sorted(Counter(r['root_cause_service'] for r in rows).items())),
        family_counts_by_service=dict(sorted(Counter(key[1] for key in families).items())),
        members=descriptions)
    return dict(families), case_family, info


def percentile(values, fraction):
    values = sorted(values)
    position = (len(values)-1) * fraction
    low, high = math.floor(position), math.ceil(position)
    return values[low] + (values[high]-values[low]) * (position-low)


def cluster_draw(groups, chosen):
    """Keep case weights when sampled families have different sizes."""
    denominator = sum(groups[key]['n'] for key in chosen)
    return tuple(math.fsum(groups[key]['sum'][i] for key in chosen) / denominator
                 for i in range(len(METRICS)))


def cluster_effect(comparison, families, case_family, scope, samples=BOOTSTRAP_RESAMPLES):
    rows = indexed(comparison['per_case'], lambda row:row['id'], 'paired case delta')
    require(len(rows) == comparison['cases'], f'Paired case count mismatch: {scope}')
    require(all(case_id in case_family for case_id in rows), f'Unknown paired case: {scope}')
    require(bool(rows), f'No paired cases: {scope}')
    groups = {}
    for key in sorted({case_family[case_id] for case_id in rows}):
        ids = [row['case'] for row in families[key]]
        require(all(case_id in rows for case_id in ids), f'Incomplete paired family: {scope} {key}')
        values = [rows[case_id]['delta'] for case_id in ids]
        require(all(len(value) == len(METRICS) and all(math.isfinite(x) for x in value)
                    for value in values), f'Invalid metric vector: {scope} {key}')
        groups[key] = dict(n=len(values), sum=tuple(math.fsum(v[i] for v in values) for i in range(3)))
    keys = list(groups)
    point = cluster_draw(groups, keys)
    for i, metric in enumerate(METRICS):
        require(math.isclose(point[i], comparison['metrics'][metric]['delta'], abs_tol=1e-14),
                f'Paired point estimate mismatch: {scope} {metric}')
    rng = random.Random('fault-family-bootstrap-v1:' + scope)
    draws = [[],[],[]]
    for _ in range(samples):
        value = cluster_draw(groups, rng.choices(keys, k=len(keys)))
        for i in range(3):
            draws[i].append(value[i])
    by_service = {}
    for service in sorted({key[1] for key in keys}):
        selected = [key for key in keys if key[1] == service]
        value = cluster_draw(groups, selected)
        by_service[service] = dict(cases=sum(groups[key]['n'] for key in selected),
            families=len(selected), delta=dict(zip(METRICS, value)))
    return dict(cases=len(rows), families=len(groups),
        family_size_distribution=dict(sorted(Counter(str(g['n']) for g in groups.values()).items())),
        metrics={metric:dict(delta=point[i], ci95=[percentile(draws[i], .025), percentile(draws[i], .975)])
                 for i,metric in enumerate(METRICS)}, by_service=by_service)


def compact_paired(after, families, case_family):
    paired = after['paired']
    result = dict(incident_bootstrap=paired['bootstrap'],
        family_bootstrap=dict(resamples=BOOTSTRAP_RESAMPLES, unit='manifest fault family',
            interval='percentile 95%', point_weighting='case weighted',
            draw_denominator='number of cases in the sampled families, including multiplicity',
            seed_average='already averaged within each incident in paired.per_case',
            status='Post hoc descriptive uncertainty analysis. No ranking changes or model fitting.',
            limitations='Few families; shared services can remain dependent. No multiplicity correction.'),
        permutation_semantics=paired['permutation_semantics'], scenarios={})
    for scenario, row in paired['scenarios'].items():
        comparisons = {}
        for name, comparison in row['comparisons'].items():
            comparisons[name] = dict(method=comparison['method'], reference=comparison['reference'],
                cases=comparison['cases'], incident_metrics=comparison['metrics'],
                family_cluster=cluster_effect(comparison, families, case_family,
                                               after['dataset'] + ':' + scenario + ':' + name))
        controls = {}
        for metric, values in row['target_relabel_controls'].items():
            controls[metric] = {key:value for key,value in values.items() if key != 'controls'}
            controls[metric]['control_count'] = len(values['controls'])
        result['scenarios'][scenario] = dict(comparisons=comparisons, target_relabel_controls=controls)
    return result


def coverage_totals(cases):
    scalar_keys = ('donor_log_records','donor_edges','donor_complete_observed_traces',
                   'donor_correlated_logs','donor_linked_logs','donor_span_records')
    totals = Counter()
    clean = [Counter(), Counter()]
    donor = Counter()
    schemas, timestamp_types, trace_columns, span_columns = Counter(), Counter(), Counter(), Counter()
    sequence_status = {'clean':Counter(), 'donor':Counter()}
    sequence_counts = Counter()
    for case in cases:
        coverage = case['coverage']
        for key in scalar_keys:
            totals[key] += coverage[key]
        totals['trace_files_available'] += int(coverage['trace_file_available'])
        totals['baseline_reuse_cases'] += int(coverage['donor_reuses_baseline'])
        diagnostics = coverage['correlation_diagnostics']
        schemas[tuple(diagnostics['log_schema_columns'])] += 1
        timestamp_types[diagnostics['timestamp_type']] += 1
        trace_columns[str(diagnostics['trace_column'])] += 1
        span_columns[str(diagnostics['span_column'])] += 1
        for side in range(2):
            clean[side].update(diagnostics['clean'][side])
            for field in ('edges','span_records'):
                clean[side]['observed_' + field] += coverage['clean_' + field][side]
        donor.update(diagnostics['donor'])
        for name in ('clean','donor'):
            evidence = coverage[name + '_sequence_evidence']
            sequence_status[name][evidence['status']] += 1
            sequence_counts[name + '_strict_pairs'] += sum(evidence['strict_pairs'])
            sequence_counts[name + '_cpg_supported_pairs'] += sum(evidence['cpg_supported_pairs'])
    correlation_keys = ('correlated_logs','correlated_matched_logs','trace_only_logs','trace_and_span_logs')
    for counts in [*clean, donor]:
        for key in correlation_keys:
            counts.setdefault(key, 0)
        counts['same_service_timestamp_tied_record_fraction'] = (
            counts['logs_in_same_service_timestamp_ties'] / counts['logs'] if counts['logs'] else None)
    return dict(cases=len(cases), totals=dict(totals), clean=[dict(x) for x in clean], donor=dict(donor),
        sequence_status={name:dict(counts) for name,counts in sequence_status.items()},
        sequence_counts=dict(sequence_counts),
        schemas=[dict(columns=list(key),cases=n) for key,n in sorted(schemas.items())],
        timestamp_types=dict(timestamp_types), trace_columns=dict(trace_columns), span_columns=dict(span_columns))


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def summarize(before_path, after_path, manifest_path):
    before = json.loads(before_path.read_text())
    after = json.loads(after_path.read_text())
    parity = validate_legacy(before, after)
    families, case_family, family_info = read_families(manifest_path, after)
    return dict(dataset=after['dataset'], data_revision=after['data_revision'],
        input_sha256=dict(before_report=digest(before_path), after_report=digest(after_path),
                          cases_manifest=digest(manifest_path)),
        parity=parity, fault_families=family_info,
        summary=after['summary'], paired=compact_paired(after, families, case_family),
        permutation_controls=after['permutation_controls'],
        sequence_status=after['sequence_status'],
        sequence_status_scope=after.get('sequence_status_scope','clean_windows'),
        healthy_only_semantics=after['healthy_only_semantics'],
        coverage=coverage_totals(after['cases']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--before', type=Path, required=True)
    parser.add_argument('--after', type=Path, required=True)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = summarize(args.before, args.after, args.cases)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(dataset=result['dataset'], parity=result['parity'],
                          families=result['fault_families']['families'], output=str(args.output))))


if __name__ == '__main__':
    main()
