"""Re-run the experiment against snapshots in scratch, without changing the checkout."""
import argparse
import hashlib
import json
from io import BytesIO
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import tarfile
import tempfile

BASE = 'f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8'
H = 'bb886b7aa730f79e17cef41607927ffea70118df'
HDIR = 'experiments/2026-12-31/h-cpg-semantics'
HERE = Path(__file__).resolve().parent
SAVED = HERE / 'results'


def run(*cmd, **opts):
    sp.run(cmd, check=True, **opts)


def snapshots(repo, work):
    archive = sp.check_output(['git', '-C', repo, 'archive', BASE, 'src', 'tests', 'eval',
                               'builder.py', 'runtime_analyzer.py', 'visualize.py'])
    base = work / 'base'
    patch = work / 'treatment'
    with tarfile.open(fileobj=BytesIO(archive)) as tar:
        tar.extractall(base, filter='data')
    shutil.copytree(base, patch)
    diff = HERE / 'native.patch'
    run('git', 'apply', '--no-index', '--check', diff, cwd=patch)
    run('git', 'apply', '--no-index', diff, cwd=patch)
    for name in ['entrypoint', 'method', 'flow']:
        rel = Path('src/offline') / (name + '.py')
        for d in [base, patch]:
            print(d.name, rel, hashlib.sha256((d / rel).read_bytes()).hexdigest())
    return base, patch


def export(source, dest, work):
    env = os.environ.copy()
    env.setdefault('COURSIER_REPOSITORIES',
                   'https://repo.maven.apache.org/maven2|https://repo.gradle.org/gradle/libs-releases')
    scala = work / 'Export.scala'
    shutil.copyfile(HERE / 'Export.scala', scala)
    run('scala-cli', 'run', scala, '--server=false', '--jvm', 'system',
        '--suppress-outdated-dependency-warning', '--', source.parent, dest, env=env)
    dot = dest / 'export.dot'
    content, count = re.subn(r' ROOT="[^"]+"', ' ROOT="fixture"', dot.read_text())
    assert count == 1
    dot.write_text(content)


def main():
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path, help='fresh output directory outside fixture/')
    parser.add_argument('--repo', type=Path, default=HERE.parents[2])
    parser.add_argument('--full', action='store_true', help='regenerate Java / DOT including H')
    parser.add_argument('--suite', action='store_true', help='also run project tests twice')
    parser.add_argument('--bench', action='store_true', help='also collect fresh timings')
    args = parser.parse_args()
    out, repo = args.out.resolve(), args.repo.resolve()
    if out.is_relative_to(HERE / 'fixture') or out.is_relative_to(SAVED):
        raise ValueError('Keep inputs and run outputs separate')
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        work = Path(scratch)
        base, patch = snapshots(repo, work)
        py = (sys.executable, '-B')

        def process(tree, *cmd):
            env = dict(os.environ, PYTHONHASHSEED='0', PYTHONPATH=str(tree),
                       MPLCONFIGDIR=str(work / 'mpl'))
            run(*py, *cmd, cwd=tree, env=env)

        process(patch, HERE / 'test_native.py')
        if args.suite:
            for tree in (base, patch):
                process(tree, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests')

        def measure(prefix, source, directory, modes):
            for mode in modes:
                process(base if mode == 'base' else patch, HERE / 'measure.py', directory,
                        source, out / f'{prefix}-{mode}.json', mode)

        def score(prefix, observations, name):
            run(*py, HERE / 'score.py', out, prefix, observations, out / name)
            if (out / name).read_bytes() != (SAVED / name).read_bytes():
                raise AssertionError(f'Inspect changed measurements in {out / name}')
            print(f'{name} reproduced byte for byte')

        parcel = HERE / 'fixture/Parcel.java'
        t = SAVED
        if args.full:
            t = out / 'parcel'
            export(parcel, t, work)
        measure('t', parcel, t, ['base', 'treatment', 'fallback'])
        if args.full:
            classes = work / 'classes'
            run('java', '-m', 'jdk.compiler/com.sun.tools.javac.Main', '-proc:none', '-d',
                classes, parcel, HERE / 'Observe.java')
            with (t / 'observed.tsv').open('w') as f:
                run('java', '-cp', classes, 'parcel.Observe', stdout=f)
            assert (t / 'observed.tsv').read_bytes() == (SAVED / 'observed.tsv').read_bytes()
        score('t', t / 'observed.tsv', 'parcel.json')

        if args.full:
            h = out / 'h'
            source = work / 'fixture/Calls.java'
            source.parent.mkdir()
            source.write_bytes(sp.check_output(['git', '-C', repo, 'show',
                                                f'{H}:{HDIR}/fixture/Calls.java']))
            export(source, h, work)
            measure('h', source, h, ['base', 'treatment'])
            observations = h / 'observed.tsv'
            observations.write_bytes(sp.check_output(['git', '-C', repo, 'show',
                                                       f'{H}:{HDIR}/results/observed.tsv']))
            score('h', observations, 'h-replay.json')
        # Both mixed controls use the new CallSite data structure. Swap only the consumer.
        for consumer, expected_roots in [('flow', 'treatment'), ('entrypoint', 'base')]:
            tree = work / ('old_' + consumer)
            shutil.copytree(patch, tree)
            rel = Path('src/offline') / (consumer + '.py')
            shutil.copyfile(base / rel, tree / rel)
            result = out / (tree.name + '.json')
            process(tree, HERE / 'controls.py', t, result)
            assert json.loads(result.read_text())['roots'] == json.loads(
                (out / 'parcel.json').read_text())[expected_roots]['roots']
            assert result.read_bytes() == (SAVED / result.name).read_bytes()
            print(f'{result.name} reproduced byte for byte')
        if args.bench:
            process(base, HERE / 'bench.py', base, patch, t / 'export.dot', out / 'timing.json')


if __name__ == '__main__':
    main()
