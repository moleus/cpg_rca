"""Measure fixed-input local costs with one build reused across all incidents."""
import argparse
import csv
import gzip
import json
from pathlib import Path
import platform
import resource
import statistics
import sys
import time

from eval.rca_artifact_rank import diagnose
from eval.rca_rank_benchmark import load_windows
from eval.rca_rank import SIGNALS, fuse, log_scores, profiles
from eval.rca_flow_projection import graph_scores, project
from eval.rca_registered_rpc import registrations


def measure(operation, repeats):
    times = []
    for _ in range(repeats):
        start = time.perf_counter()
        result = operation()
        times.append(1000 * (time.perf_counter() - start))
    return result, dict(ms=round(statistics.median(times), 4),
                        range_ms=[round(min(times),4), round(max(times),4)], n=len(times))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('artifacts', type=Path)
    parser.add_argument('dataset', type=Path)
    parser.add_argument('--cpg-root', type=Path, help='optional raw CPG directory with the PR #12 resolver')
    args = parser.parse_args()
    times = {}
    def build_registry():
        if args.cpg_root is not None:
            return registrations(args.artifacts, cpg_root=args.cpg_root)
        return registrations(args.artifacts)
    registry, times['scan_server_registrations'] = measure(build_registry, 7)
    catalog, times['build_log_rpc_catalog'] = measure(lambda: project(args.artifacts, registry=registry), 7)
    if (args.dataset / 'cases.csv').is_file():
        with (args.dataset / 'cases.csv').open() as f:
            cases = list(csv.DictReader(f))
    else:
        import pyarrow.parquet as pq
        cases = pq.read_table(args.dataset / 'cases.parquet').to_pylist()
    cases = [c for c in cases if c['dataset'] == 'RE3-OB']
    if len(cases) != 30:
        raise ValueError('expected complete RE3-OB')
    windows, times['load_30_window_pairs'] = measure(lambda: [
        load_windows(args.dataset / c['case'] / 'logs.parquet', int(c['inject_time'])) for c in cases], 5)
    features, times['extract_log_scores_30'] = measure(lambda: [log_scores(profiles(*w)) for w in windows], 5)
    routes, times['match_rpc_30'] = measure(lambda: [graph_scores(catalog, *w)[1] for w in windows], 5)
    _, times['fuse_30'] = measure(lambda: [fuse([*(s[k] for k in SIGNALS), route])
                                         for s, route in zip(features, routes)], 21)
    wire = json.dumps(catalog, separators=(',', ':'), sort_keys=True).encode()
    restored, times['load_compact_catalog'] = measure(lambda: json.loads(wire), 21)
    exact = sum(diagnose(catalog,*pair,3) == diagnose(restored,*pair,3) for pair in windows)
    if exact != len(windows):
        raise ValueError('serialized catalog changed a candidate packet')
    source_bytes = sum(p.stat().st_size for p in args.artifacts.glob('*/*.json')
                       if p.name.endswith(('.flow.json','.fsm.json')) or p.name=='trie.json')
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps(dict(platform=platform.platform(), python=sys.version,clock='perf_counter',
             flow_fsm_trie_bytes=source_bytes, optional_cpg=args.cpg_root is not None, catalog_bytes=len(wire),
             gzip_bytes=len(gzip.compress(wire, mtime=0)), identical_packets=exact, stages=times, rss_mib_process=round(peak/(1024**2 if sys.platform=='darwin' else 1024),1),
             note='Sequential stages, warm OS cache; peak includes all 30 cases in memory. Upstream CPG creation excluded.'), indent=2))


if __name__ == '__main__':
    main()
