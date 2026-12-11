"""Run all methods on the cases of one shard and score them. Usage:
python -m research.lab.logloc.run_case CASES LABELS OUTDIR SHARD NSHARDS [--only-kind K]"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import numpy as np

from . import astindex, evidence, rank, score


def fetch_repo(repo, commit, dest):
    env = dict(os.environ, GIT_TERMINAL_PROMPT='0')
    run = lambda *a: subprocess.run(['git', '-c', 'core.hooksPath=/dev/null', '-c', 'protocol.version=2', *a], cwd=dest,
                                    check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=900)
    run('init', '-q')
    run('remote', 'add', 'origin', f'https://github.com/{repo}.git')
    run('fetch', '--depth', '1', '--no-tags', '-q', 'origin', commit)
    run('-c', 'advice.detachedHead=false', 'checkout', '-q', 'FETCH_HEAD')


class Timeout(Exception):
    pass


def _alarm(*_):
    raise Timeout()


def process(case, labels, idx_cache, work):
    t0 = time.time()
    key = (case['repo'], case['commit'])
    if idx_cache.get('key') != key:
        idx_cache.clear()
        d = tempfile.mkdtemp(dir=work)
        try:
            fetch_repo(case['repo'], case['commit'], d)
            idx = astindex.build_index(d)
        finally:
            shutil.rmtree(d, ignore_errors=True)
        graph = rank.Graph(idx.N, idx.edges)
        bm = rank.Bm25(idx)
        idx_cache.update(key=key, idx=idx, graph=graph, bm=bm)
    idx, graph, bm = idx_cache['idx'], idx_cache['graph'], idx_cache['bm']
    ev = (evidence.extract_issue if case['kind'] == 'issue' else evidence.extract_desc)(case['text'])
    frame_fids, innermost, n_frames, n_mapped, frame_files = evidence.map_frames(idx, ev.frames_blocks)
    ev.lines = ev.lines[:200]
    site_w, pure_log, n_matched = evidence.match_sites(idx, ev)
    texts = {'logs': (ev.logs_text, True), 'issue': (ev.prose_text, False), 'logs+issue': (ev.full_text, True)}
    # ---- scoring part (labels enter here only) ----
    labs, unresolved = score.resolve_labels(idx, labels)
    rec = dict(id=case['id'], kind=case['kind'], source=case['source'], partition=case['partition'], repo=case['repo'],
               N=idx.N, n_edges=int(len(idx.edges)), n_files=len(idx.files), n_labels=len(labels), n_unresolved=unresolved,
               n_frames=n_frames, n_frames_mapped=n_mapped, n_evidence_lines=len(ev.lines), n_sites_matched=len(site_w),
               n_log_lines_matched=n_matched, has_traceback=bool(ev.frames_blocks), n_text=len(case['text']))
    if not labs:
        rec['skipped'] = 'no label resolved at commit'
        return rec
    site_fids = sorted(site_w, key=lambda x: -site_w[x])
    cls, info = score.distance_class(graph, labs, frame_fids, site_fids)
    rec.update(cls=cls, dir=info['dir'])
    log_call_fids = set(f for f, typ, _, _, _ in idx.sites if typ == 'log')
    rec['label_has_log_call'] = any(l in log_call_fids for l in labs)
    rec['label_has_site'] = any(l in set(f for f, *_ in idx.sites) for l in labs)
    rec['label_in_frame_file'] = any(idx.funcs[l]['file'] in set(frame_files) for l in labs)
    rec['n_label_edges'] = int(sum(graph.deg[l] for l in labs))
    file_of = np.array([r['file_id'] for r in idx.funcs])
    label_files = set(int(file_of[l]) for l in labs)
    rec['random'] = {'func': score.random_expectation(idx.N, len(labs)),
                     'file': score.random_expectation(len(idx.files), len(label_files))}
    res = {}
    for cond, m, s, meta in rank.run_conditions(idx, graph, bm, texts, frame_fids, site_w):
        res.setdefault(cond, {})[m] = {'f': score.tie_metrics(s, labs), 'F': score.file_metrics(s, file_of, len(idx.files), label_files)}
        res[cond].setdefault('_meta', meta)
    rec['res'] = res
    rec['seconds'] = round(time.time() - t0, 1)
    return rec


def main():
    cases_p, labels_p, outdir, shard, nshards = sys.argv[1:6]
    shard, nshards = int(shard), int(nshards)
    kinds = None
    if '--only-kind' in sys.argv:
        kinds = sys.argv[sys.argv.index('--only-kind') + 1]
    cases = [json.loads(l) for l in open(cases_p)]
    if kinds:
        cases = [c for c in cases if c['kind'] == kinds]
    limit = None
    if '--limit' in sys.argv:
        limit = int(sys.argv[sys.argv.index('--limit') + 1])
    cases.sort(key=lambda c: (c['repo'], c['commit'], c['id']))
    cases = cases[shard::nshards]
    if limit:
        cases = cases[:limit]
    labels = json.load(open(labels_p))
    os.makedirs(outdir, exist_ok=True)
    work = tempfile.mkdtemp()
    idx_cache = {}
    signal.signal(signal.SIGALRM, _alarm)
    with open(os.path.join(outdir, f'records-{shard}.jsonl'), 'w') as out:
        for c in cases:
            signal.alarm(1500)
            try:
                rec = process(c, labels[c['id']], idx_cache, work)
            except Exception as e:  # keep the shard going; the error is part of the result
                rec = dict(id=c['id'], source=c['source'], partition=c['partition'], repo=c['repo'], error=f'{type(e).__name__}: {str(e)[:300]}')
                idx_cache.clear()
            finally:
                signal.alarm(0)
            out.write(json.dumps(rec) + '\n')
            out.flush()
            print(c['id'], rec.get('cls'), rec.get('error'), rec.get('seconds'), flush=True)


if __name__ == '__main__':
    main()
