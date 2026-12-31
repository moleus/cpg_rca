"""Reproduce the benchmark in a fresh directory, without exporting any raw inputs."""
import argparse
import csv
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import random
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REV = '4b5f19ba00faaa4528dde07045dc49c01e317493'
JAR = 'https://repo.maven.apache.org/maven2/org/eclipse/jetty/jetty-server/11.0.24/jetty-server-11.0.24-sources.jar'
SHA = 'da1b6e2ccfd8c01448a1e743c0caeea4cafe0581ec70e74c0bed34eae58df432'
SOURCES = {
    'features.py': 'd501a0bf7fac8045420003703f15285e12a5ac7d749875b62bdd353fb1812a9f',
    'javafacts.py': '56be8e1102f44e0c906b2308f8dea7e746f7fd49db0046416f1ab03d7704bc93',
    'observe.py': '761b2331e50f87a10c0b1a9ef384bd6f9a057d75f3e8a5e8b7990b2886893bcd',
    'slices.py': '42e1b240cf14bc2a33e98113bc99722dc5389b63dc7a4520e89468f14b7a8ded',
    'snapshot.py': '502948dbafc32a5cd06bbfaa992b569d8c64cd4cfc419778e6baca725934228c',
    'train.py': 'f1283361d87f127f5c639c77c4d1ddebf96945cd263f49bcc59d4474742bc1e1',
}
MODES = ('stock-cold', 'cache-cold', 'stock-hot', 'cache-hot')
BATCHES = (1, 4, 16)
TRIALS = 6
SEED = 20261231


def verify(data, expected):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f'Input checksum mismatch, expected {expected}')
    return data


def prepare(root, jar):
    for line in (HERE / 'requirements.txt').read_text().splitlines():
        pkg, pin = line.split('==')
        if version(pkg) != pin:
            raise RuntimeError(f'Required {line}')
    data = jar.read_bytes() if jar else subprocess.check_output(['curl', '-fsS', '--max-time', '90', JAR])
    (root / 'sources.jar').write_bytes(verify(data, SHA))
    for name, sha in SOURCES.items():
        content = subprocess.check_output(['git', 'show', f'{REV}:research/scale/{name}'], cwd=HERE)
        (root / name).write_bytes(verify(content, sha))


def launch(root, core, cmd, capture=True):
    env = dict(os.environ, BG_CORE=str(core), PYTHONPATH=str(root), PYTHONHASHSEED='0',
               OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
    return subprocess.Popen([sys.executable, '-B', str(HERE / 'worker.py'), *cmd], cwd=root,
                            env=env, stdout=subprocess.PIPE if capture else None)


def finish(proc):
    data = proc.communicate()[0]
    if proc.returncode:
        raise RuntimeError(f'Worker exited with {proc.returncode}')
    return json.loads(data) if data else None


def write_csv(name, rows):
    with name.open('w', newline='') as h:
        w = csv.DictWriter(h, fieldnames=list(rows[0]), lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def run(root, out, cores, parity):
    builds, samples = [], []
    manifest = None
    for i in range(TRIALS):
        row, graph = finish(launch(root, cores[i % 2], ['build']))
        if manifest and manifest != graph:
            raise RuntimeError('Snapshot mismatch')
        manifest = graph
        builds.append(dict(rep=i+1, **row))
    write_csv(out / 'build.csv', builds)
    print('Snapshot verified across builds.', flush=True)
    finish(launch(root, cores[0], ['oracle'], capture=False))
    oracle = json.loads((root / 'oracle.json').read_text())
    hashes = dict(snapshot=manifest, **oracle)
    (out / 'identity.json').write_text(json.dumps(hashes, sort_keys=True, indent=2) + '\n')
    ref = HERE / 'identity.json'
    if ref.exists() and hashes != json.loads(ref.read_text()):
        raise RuntimeError('Different graph, workload, features, model or output')
    if parity:
        return
    rng = random.Random(SEED)
    for rep in range(1, TRIALS+1):
        order = list(range(16))
        rng.shuffle(order)
        pairs = [[(mode, v, b) for v in ('flat', 'full')] for mode in (*MODES, 'rank') for b in BATCHES]
        for state in ('cold', 'hot'):
            pairs.append([(f'{recipe}-{state}', 'features', 16) for recipe in ('stock', 'cache')])
        rng.shuffle(pairs)
        for k, pair in enumerate(pairs):
            work = []
            for j, (mode, v, b) in enumerate(pair):
                side = (rep+j) % 2
                cmd = ['measure', mode, v, str(b), json.dumps(order)]
                work.append((dict(rep=rep, pair=k+1, side=side, mode=mode, variant=v, batch=b),
                             launch(root, cores[side], cmd)))
            for key, proc in work:
                samples.append(key | finish(proc))
        write_csv(out / 'runs.csv', samples)
        print(f'{rep}/{TRIALS} replications verified.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='New directory for aggregates')
    parser.add_argument('--jar', type=Path, help='Optional pinned local Maven source archive')
    parser.add_argument('--parity', action='store_true', help='Only rebuild and check CLI and feature parity')
    args = parser.parse_args()
    cores = sorted(os.sched_getaffinity(0))
    if len(cores) < 2 or platform.python_version() != '3.12.14':
        parser.error('Use Linux, Python 3.12.14 and at least two available CPUs')
    args.out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        root = Path(tmp).resolve()
        prepare(root, args.jar)
        run(root, args.out, cores[:2], args.parity)


if __name__ == '__main__':
    main()
