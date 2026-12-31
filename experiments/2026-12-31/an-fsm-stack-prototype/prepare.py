"""Reconstruct pinned snapshots in a new directory without editing the checkout."""
import io
import os
from pathlib import Path
import shutil
import subprocess as sp
import tarfile
import sys

HERE = Path(__file__).resolve().parent
BASE = 'f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8'
UP = 'a8b8ab1e203583dc11d686ac53a4e0bba29af1c9'
T = 'ca2262040aa119410d7d33c56d9c96927edf93a0'
AC = 'a1e10cbe2edeefa959b68ad527642ea126b542de'
AJ = '2746e458b9f1a7a4dc51c2da739b23b6e6aee960'
CONTROLS = {T: 't-call-prototype', AC: 'ac-fixed-roots', AJ: 'aj-fsm-context'}


def stage(repo, out):
    def archive(dst, rev, *paths):
        data = sp.check_output(['git', '-C', repo, 'archive', rev, *paths])
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            tar.extractall(dst, filter='data')

    paths = ['src', 'tests', 'builder.py', 'runtime_analyzer.py', 'visualize.py']
    archive(out / 'base', BASE, *paths, 'eval')
    archive(out / 'up', UP, *paths, 'eval/coverage.py', 'eval/compare.py',
            'eval/comparison/run.py', 'eval/comparison/metrics.py',
            'eval/comparison/baselines/prins_data.py')
    for rev, name in CONTROLS.items():
        path = 'experiments/2026-12-31/' + name
        archive(out, rev, path)
        (out / path).rename(out / ('refs-' + name.split('-')[0]))

    for name in ['an', 'ac', 'acan']:
        dest = out / name
        shutil.copytree(out / 'base', dest)
        if name.startswith('ac'):
            sp.run(['git', 'apply', '--no-index', out / 'refs-ac/fixed.patch'], cwd=dest, check=True)
        if name.endswith('an'):
            sp.run(['git', 'apply', '--no-index', HERE / 'entry.patch'], cwd=dest, check=True)
            shutil.copyfile(HERE / 'stack_fsm.py', dest / 'src/offline/stack_fsm.py')


def java(out, existing=None):
    toy = out / 'services/toys'
    toy.mkdir(parents=True)
    t = out / 'refs-t'
    ac = out / 'refs-ac'
    classes = out / 'classes'
    sp.run(['java', '-m', 'jdk.compiler/com.sun.tools.javac.Main', '-proc:none', '-g:lines,source',
            '-d', classes, HERE / 'fixture/Toys.java', HERE / 'Observe.java',
            ac / 'fixture/Relay.java', t / 'fixture/Parcel.java',
            ac / 'ObserveRelay.java', ac / 'ObserveParcel.java'], check=True)
    for service, driver, folder in [('toys', 'toys.Observe', None), ('relay', 'relay.ObserveRelay', ac),
                                    ('parcel', 'parcel.ObserveParcel', t)]:
        cmd = ['java', '-cp', classes, driver]
        first, second = [sp.run(cmd, check=True, capture_output=True) for _ in range(2)]
        traces = first.stderr if folder else first.stdout
        assert traces and traces == (second.stderr if folder else second.stdout)
        (out / (service + '.txt')).write_bytes(traces)
        if folder:
            assert traces == (ac / 'results' / (service + '.stderr')).read_bytes()
            dest = out / 'services' / service
            dest.mkdir()
            for f in ['export.dot', 'native.tsv']:
                shutil.copyfile(folder / 'results' / f, dest / f)

    if existing is None:
        env = os.environ.copy()
        env.setdefault('COURSIER_REPOSITORIES',
                       'https://repo.maven.apache.org/maven2|https://repo.gradle.org/gradle/libs-releases')
        sp.run(['scala-cli', 'run', t / 'Export.scala', '--server=false', '--jvm', 'system',
                '--suppress-outdated-dependency-warning', '--', HERE / 'fixture', toy],
               check=True, env=env)
    else:
        for f in ['export.dot', 'native.tsv']:
            shutil.copyfile(existing / f, toy / f)
    # The absolute source directory is the only machine-specific input field.
    import re
    dot = toy / 'export.dot'
    content, n = re.subn(' ROOT="[^"]+"', ' ROOT="fixture"', dot.read_text())
    assert n == 1
    dot.write_text(content)


if __name__ == '__main__':
    out = Path(sys.argv[1]).resolve()
    out.mkdir()
    stage(HERE.parents[2], out)
    java(out, Path(sys.argv[2]) if len(sys.argv) > 2 else None)
