"""Local, disposable snapshots of f8bb418, T and AC. Requires Python 3.12 and git."""
import argparse
from collections import Counter
from hashlib import sha256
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
T = 'ca2262040aa119410d7d33c56d9c96927edf93a0'
TDIR = 'experiments/2026-12-31/t-call-prototype'
HERE = Path(__file__).resolve().parent
SAVED = HERE / 'results'


def checkout(repo, dest, sha, *paths):
    data = sp.check_output(['git', '-C', repo, 'archive', sha, *paths])
    with tarfile.open(fileobj=BytesIO(data)) as tar:
        tar.extractall(dest, filter='data')


def snapshots(repo, work):
    base, coupled, fixed = [work / name for name in ('base', 'coupled', 'fixed')]
    checkout(repo, base, BASE, 'src', 'tests', 'eval', 'builder.py', 'runtime_analyzer.py', 'visualize.py')
    checkout(repo, work / 't', T, TDIR)
    t = work / 't' / TDIR
    for line in (t / 'SHA256SUMS').read_text().splitlines():
        checksum, key = line.split('  ')
        assert sha256((t / key).read_bytes()).hexdigest() == checksum
    for dest, patch in [(coupled, t / 'native.patch'), (fixed, HERE / 'fixed.patch')]:
        shutil.copytree(base, dest)
        sp.run(['git', 'apply', '--check', '--no-index', patch], check=True, cwd=dest)
        sp.run(['git', 'apply', '--no-index', patch], check=True, cwd=dest)
    offline = Path('src/offline')
    assert (base / offline / 'entrypoint.py').read_bytes() == (fixed / offline / 'entrypoint.py').read_bytes()
    assert (coupled / offline / 'method.py').read_bytes() == (fixed / offline / 'method.py').read_bytes()

    def parts(tree):
        s = (tree / offline / 'flow.py').read_text()
        i, j = s.index('    def all_entrypoints('), s.index('    def _expand_method(')
        return s[:i], s[i:j], s[j:]
    assert parts(fixed) == (parts(coupled)[0], parts(base)[1], parts(coupled)[2])
    for tree in (base, coupled, fixed):
        for file in ('entrypoint.py', 'method.py', 'flow.py'):
            print(tree.name, file, sha256((tree / offline / file).read_bytes()).hexdigest())
    return base, coupled, fixed, t


def tests(base, coupled, ac, t, env, suite):
    def py(tree, *args, capture=False):
        e = dict(env, PYTHONPATH=os.pathsep.join([str(tree), str(t)]))
        return sp.run([sys.executable, '-B', *args], cwd=tree, env=e, check=not capture,
                      capture_output=capture, text=True)

    if suite:
        for tree in (base, coupled, ac):
            print('project suite', tree.name)
            py(tree, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests')
    print('unchanged T tests on T')
    py(coupled, t / 'test_native.py')
    print('unchanged T tests on AC, incompatible structural assertions are listed explicitly')
    result = py(ac, t / 'test_native.py', capture=True)
    failures = re.findall(r'^FAIL: (test_\w+)', result.stderr, flags=re.M)
    print(result.stderr.split('====')[0].strip())
    assert result.returncode == 1 and set(failures) == {
        'test_abstract_generated_and_self_do_not_spend_slots', 'test_duplicate_edges_and_reversed_edge',
        'test_exact_before_lexical_and_no_fill_with_unrelated_names',
        'test_external_only_no_name_based_internal_substitution', 'test_missing_edges_and_unresolved_field'}
    assert result.stderr.count('line 41, in check_targets') == 5 and 'ERROR:' not in result.stderr
    print('T scenarios with independent structural and expansion assertions on AC')
    py(ac, HERE / 'test_separation.py')
    py(ac, HERE / 'test_ac.py')


def regenerate(t, out, work, env):
    env.setdefault('COURSIER_REPOSITORIES',
                   'https://repo.maven.apache.org/maven2|https://repo.gradle.org/gradle/libs-releases')
    sources = [t / 'fixture/Parcel.java', HERE / 'fixture/Relay.java']
    classes = work / 'classes'
    sp.run(['java', '-m', 'jdk.compiler/com.sun.tools.javac.Main', '-proc:none', '-d', classes,
            *sources, HERE / 'ObserveParcel.java', HERE / 'ObserveRelay.java'], check=True)
    for name, source, reference in [('parcel', sources[0], t / 'results'), ('relay', sources[1], SAVED)]:
        target = out / (name + '-fresh')
        target.mkdir()
        stderr = target / (name + '.stderr')
        with stderr.open('wb') as f:
            sp.run(['java', '-cp', classes, name + '.Observe' + name.title()], stderr=f, check=True)
        assert stderr.read_bytes() == (SAVED / stderr.name).read_bytes()
        sp.run(['scala-cli', 'run', t / 'Export.scala', '--server=false', '--jvm', 'system',
                '--suppress-outdated-dependency-warning', '--', source.parent, target], env=env, check=True)
        dot = target / 'export.dot'
        data, num = re.subn(' ROOT="[^"]+"', ' ROOT="fixture"', dot.read_text())
        assert num == 1
        dot.write_text(data)
        assert Counter(data.splitlines()) == Counter((reference / dot.name).read_text().splitlines())
        assert (target / 'native.tsv').read_bytes() == (reference / 'native.tsv').read_bytes()
        print(name, 'Java witnesses, complete DOT line multiset and native pairs verified')


def main():
    if not __debug__:
        raise RuntimeError('Enable Python assertions')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path, help='unused directory outside fixture and results')
    p.add_argument('--repo', type=Path, default=HERE / '../../..')
    p.add_argument('--full', action='store_true', help='also verify Java and Joern regeneration')
    p.add_argument('--suite', action='store_true', help='run project pytest suite on all variants')
    args = p.parse_args()
    out = args.out.resolve()
    if any(out.is_relative_to(x) for x in [SAVED, HERE / 'fixture']):
        raise ValueError('Preserve the inputs')
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=out) as temp:
        work = Path(temp)
        inputs = snapshots(args.repo.resolve(), work)
        env = dict(os.environ, PYTHONHASHSEED='0', MPLCONFIGDIR=str(work / 'mpl'))
        tests(*inputs, env, args.suite)
        if args.full:
            regenerate(inputs[-1], out, work, env)
        sp.run([sys.executable, '-Bu', HERE / 'compare.py', *inputs, SAVED, out], check=True, env=env)
        for name in ('parcel.json', 'relay.json', 'parcel-fsms.json', 'relay-fsms.json'):
            assert (out / name).read_bytes() == (SAVED / name).read_bytes(), name
            print(name, 'reproduced byte for byte')


if __name__ == '__main__':
    main()
