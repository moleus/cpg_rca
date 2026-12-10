"""Check evidence coverage and paired controls for the workload replay."""
from collections import Counter
import copy
from pathlib import Path
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

from research.workload_noise_ablation import (
    Traffic, LEGACY_METHODS, METHODS, PERMUTATION_METHODS,
    dataset_service_universe, extract, load_metrics, paired_report,
    permutation_coverage, replay, score, sequence_evidence,
)


class WorkloadControlsTest(unittest.TestCase):
    def test_legacy_scores_remain_exact(self):
        before = Traffic(logs=Counter({('A','ok'):4}), edges=Counter({('A','B'):4}))
        after = Traffic(logs=Counter({('A','error'):2}), edges=Counter({('A','C'):2}))
        result = score(before, after, {}, {}, ('A','B','C'))
        base = {'A':2/61}
        with_rpc = dict(base, B=1/61, C=1/62)
        expected = dict(logs=base, rpc=with_rpc, sequence_cpg=base,
            combined=with_rpc, combined_no_cpg=with_rpc,
            combined_shuffled_cpg=with_rpc, matched_log_nodes=base)
        self.assertEqual({k:result[k] for k in LEGACY_METHODS}, expected)

    def test_edges_add_information_when_marginals_do_not_change(self):
        before = Traffic(edges=Counter({('A','B'):10, ('C','D'):10}))
        after = Traffic(edges=Counter({('A','D'):10, ('C','B'):10}))
        result = score(before, after, {}, {})
        self.assertEqual(result['logs_rpc_marginals'], {})
        self.assertEqual(result['logs_rpc_marginals_normalized'], {})
        self.assertEqual(set(result['logs_rpc_normalized']), {'B','D'})

    def test_missing_trace_data_cannot_supply_a_vote(self):
        before = Traffic(logs=Counter({('A','ok'):4}))
        after = Traffic(logs=Counter({('A','error'):2}))
        result = score(before, after, {}, {})
        self.assertTrue(all(v == result['logs'] for v in result.values()))
        self.assertTrue(all(not v for v in score(Traffic(), Traffic(), {}, {}).values()))

    def test_no_observation_differs_from_observed_zero_edges(self):
        after = Traffic(edges=Counter({('A','B'):4}), span_records=4)
        absent = score(Traffic(), after, {}, {})
        observed = score(Traffic(span_records=1), after, {}, {})
        self.assertEqual(absent['logs_rpc_marginals'], {})
        self.assertEqual(set(observed['logs_rpc_marginals']), {'B'})
        self.assertEqual(observed['logs_rpc_normalized'], {})

    def test_deterministic_replay_and_degenerate_permutations(self):
        a = Traffic(logs=Counter({('A','ok'):4}), edges=Counter({('A','B'):4}))
        b = Traffic(logs=Counter({('A','error'):2}), edges=Counter({('A','C'):2}))
        args = ([a,b], [a,b], {}, {}, {'case':'toy', 'root_cause_service':'C'}, ('A','B','C'))
        self.assertEqual(replay(*args), replay(*args))
        one = permutation_coverage(('A',))
        self.assertEqual(one['status'], 'NOT_EVALUABLE')
        self.assertEqual(one['distinct_mappings'], 1)
        self.assertEqual(one['identity_mappings'], 20)

    def test_load_ratios_use_actual_record_counts(self):
        clean = [Traffic(logs=Counter({('A','ok'):4})), Traffic()]
        added = [Traffic(logs=Counter({('A','ok'):2})), Traffic(logs=Counter({('B','ok'):5}))]
        actual = [a.add(b) for a,b in zip(clean, added)]
        result = load_metrics(clean, actual, added)
        self.assertEqual(result['added_logs'], [2,5])
        self.assertEqual(result['observed_logs'], [6,5])
        self.assertEqual(result['added_logs_ratio_to_clean'], [.5,None])

    def test_one_sided_sequence_is_not_evaluable_by_legacy_channel(self):
        one = Traffic(pairs=Counter({('A','first','second'):1}))
        result = sequence_evidence([one,Traffic()], {'A':{('first','second')}})
        self.assertEqual(result['status'], 'NOT_EVALUABLE')
        self.assertTrue(result['extracted_pairs_available'])
        self.assertFalse(result['channel_evaluable'])

    def test_schema_ids_order_and_counts_are_reported(self):
        rows = []
        for ts, message, trace in [(410,'first','1'), (411,'second','1'),
                                    (710,'first','2'), (711,'second','2'),
                                    (1010,'first','3'), (1011,'second','3'),
                                    (1012,'first','3'), (1012,'second','3')]:
            rows.append(dict(timestamp=ts, container_name='A', message=message,
                             traceID=trace*32, spanID='4'*16))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'logs.parquet'
            pq.write_table(pa.Table.from_pylist(rows), path)
            clean, donor, coverage = extract(path, None, 1000, lambda s,m:m,
                                             {'A':{('first','second')}})
        self.assertEqual([sum(t.pairs.values()) for t in clean], [1,1])
        self.assertEqual(coverage['clean_sequence_evidence']['status'], 'EVALUATED')
        diagnostics = coverage['correlation_diagnostics']
        self.assertEqual(diagnostics['timestamp_type'], 'int64')
        self.assertEqual(diagnostics['trace_column'], 'traceID')
        self.assertEqual(diagnostics['clean'][1]['correlated_logs'], 4)
        self.assertEqual(diagnostics['clean'][1]['logs_in_same_service_timestamp_ties'], 2)
        self.assertEqual(diagnostics['clean'][1]['same_service_timestamp_tied_buckets'], 1)
        self.assertFalse(coverage['trace_file_available'])
        self.assertEqual(coverage['donor_linked_logs'], 0)
        self.assertEqual(sum(sum(t.pairs.values()) for t in donor), 1)

    def test_user_id_does_not_create_request_correlation(self):
        rows = [dict(timestamp=ts, container_name='A', message=message, user_id='same-user')
                for ts,message in [(710,'first'), (711,'second'), (1010,'first'), (1011,'second')]]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'logs.parquet'
            pq.write_table(pa.Table.from_pylist(rows), path)
            _, _, coverage = extract(path, None, 1000, lambda s,m:m)
        self.assertEqual(coverage['clean_sequence_evidence']['status'], 'NOT_EVALUABLE')
        self.assertEqual(coverage['clean_sequence_evidence']['strict_pairs'], [0,0])
        self.assertIsNone(coverage['correlation_diagnostics']['trace_column'])

    def test_one_control_universe_uses_all_cases_and_catalog_services(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for i,service in enumerate(('A','B')):
                path = Path(tmp)/f'{i}.parquet'
                pq.write_table(pa.Table.from_pylist([
                    dict(timestamp=710,container_name=service,message='ok')]),path)
                paths.append((path,None))
            names = dataset_service_universe([{'inject_time':1000}]*2, paths, ('C',))
        self.assertEqual(names, ('A','B','C'))

    def test_bootstrap_resamples_cases_not_repeated_noise_seeds(self):
        cases = []
        for i in range(2):
            ranks = {m:[2,2] for m in (*METHODS,*PERMUTATION_METHODS)}
            ranks['logs'] = [2,2] if i == 0 else [1,1]
            ranks['rpc'] = [1,1] if i == 0 else [2,2]
            cases.append(dict(id=str(i),runs=[dict(scenario='random_mix',level=3,seed=0,rank=ranks)]))
        repeated = copy.deepcopy(cases)
        for case in repeated:
            case['runs'] *= 5
        first = paired_report(cases, bootstrap_samples=40)
        second = paired_report(repeated, bootstrap_samples=40)
        self.assertEqual(first, second)
        effect = first['scenarios']['random_mix:3']['comparisons']['rpc_vs_logs']
        self.assertEqual(effect['cases'], 2)
        self.assertEqual(effect['metrics']['top1']['delta'], 0)
        self.assertEqual(effect['metrics']['top1']['ci95'], [-1,1])


if __name__ == '__main__':
    unittest.main()
