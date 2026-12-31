"""Private subprocess entry point. Inputs are generated in this run's private temporary directory."""
import gc
import json
import os
from pathlib import Path
import pickle
import sys
import time

import train
from workload import CLOCK, N, Session, build, check, digest, load_models, oracle, rss, score, select


def read_private(path):
    with path.open('rb') as h:
        return pickle.load(h)


def measure(root, mode, variant, batch, order):
    lines, expected = json.loads((root / 'query.json').read_text())
    ext = mode.startswith('cache')
    hot = mode.endswith('hot')
    rank_only = mode == 'rank'
    features_only = variant == 'features'
    check(sorted(order) == list(range(N)) and N % batch == 0, 'batch specification')
    entry, _ = rss()
    t = CLOCK()
    if rank_only:
        held = read_private(root / 'held.p')
    else:
        graph = read_private(root / 'graph.p')
    loaded = CLOCK()
    if not features_only:
        models = load_models(root, variant)
    end = CLOCK()
    gc.collect()
    baseline, _ = rss()
    t0 = CLOCK()
    if hot:
        session = Session(graph, ext)
        for i in order:
            session.extract(lines[i])
    warm = CLOCK() - t0 if hot else 0
    ready, _ = rss()
    # ns accumulated over the entire trace. Only B=1 isolates scores by stratum.
    feature = rank = cpu = located = unlocated = rank_yes = rank_no = 0
    outputs = [None] * N
    for start in range(0, N, batch):
        chunk = order[start:start+batch]
        tc = time.process_time_ns()
        a = CLOCK()
        if not rank_only and not hot:
            session = Session(graph, ext)
        cols = []
        for i in chunk:
            if rank_only:
                cols.append(held[i])
            else:
                x = CLOCK()
                cols.append(select(session.extract(lines[i])))
                spent = CLOCK() - x
                if i % 2:
                    unlocated += spent
                else:
                    located += spent
        b = CLOCK()
        if not features_only:
            names, shuffle = train.columns(variant, list(cols[0]))
            out = score(cols, names, models)
        c = CLOCK()
        cpu += time.process_time_ns() - tc
        feature += b-a if not rank_only else 0
        rank += c-b if not features_only else 0
        if not features_only:
            if batch == 1:
                if chunk[0] % 2:
                    rank_no += c-b
                else:
                    rank_yes += c-b
            for i, triple in zip(chunk, out):
                outputs[i] = digest(*triple)
            del out, triple
        del cols
        if not hot and not rank_only:
            del session
    final, peak = rss()
    if not features_only:
        check(outputs == expected[variant], ('score mismatch', mode, variant, batch))
    return dict(load_ns=loaded-t, model_ns=end-loaded, warm_ns=warm, feature_ns=feature,
                rank_ns=rank, total_ns=feature+rank, cpu_ns=cpu,
                feature_yes_ns=located, feature_no_ns=unlocated,
                rank_yes_ns=rank_yes, rank_no_ns=rank_no,
                entry_kib=entry, baseline_kib=baseline, ready_kib=ready,
                final_kib=final, peak_kib=peak)


def main():
    root = Path.cwd()
    os.sched_setaffinity(0, {int(os.environ["BG_CORE"])})
    stage, *args = sys.argv[1:]
    if stage == 'build':
        graph, timing, metadata = build('sources.jar')
        with (root / 'graph.p').open('wb') as h:
            pickle.dump(graph, h, protocol=5)
        data = [timing, metadata]
    elif stage == 'oracle':
        oracle(root, read_private(root / 'graph.p'))
        return
    else:
        mode, variant, batch, order = args
        data = measure(root, mode, variant, int(batch), json.loads(order))
    print(json.dumps(data), flush=True)


if __name__ == '__main__':
    main()
