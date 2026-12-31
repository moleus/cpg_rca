"""Fresh Linux run. Store raw artifacts outside the checkout. See README.md."""
from hashlib import sha256
from pathlib import Path
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess as sp
import sys
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE = 'f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8'
RELEASE = 'https://repo.maven.apache.org/maven2/com/squareup/retrofit2/converter-gson/2.9.0/converter-gson-2.9.0'
LOCK = {
    'release.pom': '62782a151a64db28c02dd92026a3867baf34d1a8f249f8942c32dff4b5a5e78f',
    'release-sources.jar': 'a60ca7c578062c752b6a2d3009b3e082c411f43f18ae7844697b1ee6de705777',
    'retrofit-2.9.0.jar': 'e6ea1929c46852f5bec66ab3357da383476cef4e8d1deefdbf195b79cc4d6581',
    'okhttp-3.14.9.jar': '2570fab55515cbf881d7a4ceef49fc515490bc027057e666776a2832465aeca0',
    'okio-1.17.2.jar': 'f80ce42d2ffac47ad4c47e1d6f980d604d247ceb1a886705cf4581ab0c9fe2b8',
    'gson-2.8.5.jar': '233a0149fc365c9f6edbd683cfe266b19bdc773be98eabdaf6b3c924b48e7d81',
    'javasrc2cpg_3-4.0.722.jar': 'cd5449f4c103ec2cd02e55d110afa17b02575df793e4fb683670df83c016fb63',
    'joern-cli_3-4.0.722.jar': 'cbe3db5f5fdf0f9b0e70d608aa5e2402c7cfcb28620379def09054ef4c11cede',
}
JAVA = ['java', '-Xmx3g', '-XX:ActiveProcessorCount=4']
JAVAC = ['javac', '--release', '17', '-proc:none', '-encoding', 'UTF-8']
FRONT = 'io.joern.javasrc2cpg.Main'
EXPORT = 'io.joern.joerncli.JoernExport'
MODES = ['none', 'decoy', 'full']
DATA = ['fixture', 'release']


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def stable(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def source_id(src):
    return stable({str(p.relative_to(src)): digest(p) for p in src.rglob('*.java')})


def save(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + '\n')


def measure(folder, stage, cmd):
    with (folder / (stage + '.out')).open('wb') as out, (folder / (stage + '.err')).open('wb') as err:
        start = time.monotonic()
        child = sp.Popen(cmd, cwd=folder, stdout=out, stderr=err)
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        elapsed = time.monotonic() - start
        if child.returncode:
            raise RuntimeError(f'{stage} exited {child.returncode}, see {folder}/{stage}.err')
        return dict(wall_s=round(elapsed, 3), cpu_s=round(usage.ru_utime + usage.ru_stime, 3),
                    rss_kib=usage.ru_maxrss)


def resolve(work, pom, name, compile_only=False):
    target = work / (name + '.cp')
    extra = ['-DincludeScope=compile'] if compile_only else []
    settings = ['-s', os.environ['AQ_MAVEN_SETTINGS']] if 'AQ_MAVEN_SETTINGS' in os.environ else []
    sp.run(['mvn', *settings, '-B', '-ntp', '-q', '-f', pom,
            'org.apache.maven.plugins:maven-dependency-plugin:3.8.1:build-classpath',
            '-Dmdep.outputFile=' + str(target), *extra], cwd=work, check=True)
    return [Path(p) for p in target.read_text().strip().split(os.pathsep)]


def classpath(jars):
    return os.pathsep.join(map(str, jars))


def compile_src(work, name, src, deps):
    out = work / (name + '-classes')
    sp.run([*JAVAC, '-sourcepath', work / 'empty', '-classpath', classpath(deps or [work / 'empty']),
            '-d', out, *sorted(src.rglob('*.java'))], check=True)
    return out


def prepare(work):
    sp.run(['git', 'diff', '--exit-code', BASE, '--', 'builder.py', 'src/offline'], cwd=ROOT, check=True)
    work.mkdir(parents=True)
    (work / 'empty').mkdir()
    for suffix in ['.pom', '-sources.jar']:
        dest = work / ('release' + suffix)
        sp.run(['curl', '-fsSL', RELEASE + suffix, '-o', dest], check=True)
        assert digest(dest) == LOCK[dest.name]
    with zipfile.ZipFile(work / 'release-sources.jar') as archive:
        for entry in archive.namelist():
            if entry.endswith('.java'):
                archive.extract(entry, work / 'release')
    jars = resolve(work, HERE / 'pom.xml', 'joern')
    deps = resolve(work, work / 'release.pom', 'release', True)
    assert set(p.name for p in deps) == {n for n in LOCK if not n.startswith(('release', 'joern-', 'javasrc'))}
    assert not set(p.name for p in deps) & set(p.name for p in jars)
    locked = {p.name: digest(p) for p in [*jars, *deps, work / 'release.pom', work / 'release-sources.jar']}
    assert all(locked.get(k) == v for k, v in LOCK.items())
    fixture = HERE / 'fixture'
    for name in ('api', 'support', 'control'):
        required = [work / 'api.jar'] if name == 'support' else []
        compiled = compile_src(work, name, fixture / name, required)
        sp.run(['jar', '--create', '--file', work / (name + '.jar'), '--date=2020-01-01T00:00:00Z',
                '-C', compiled, '.'], check=True)
    local = [work / 'api.jar', work / 'support.jar']
    compile_src(work, 'release', work / 'release', deps)
    app = compile_src(work, 'app', fixture / 'app', local)
    driver = compile_src(work, 'driver', fixture / 'driver', [*local, app])
    sp.run(['javac', '-proc:none', '-d', work / 'oracle', HERE / 'Oracle.java'], check=True)
    with (work / 'help').open('w') as stream:
        sp.run([*JAVA, '-cp', classpath(jars), FRONT, '--help'], check=True, stdout=stream)
    assert '--inference-jar-paths' in (work / 'help').read_text()
    metadata = dict(base=BASE, java=sp.check_output(['java', '-version'], stderr=sp.STDOUT, text=True).splitlines()[:2],
                    javac=sp.check_output(['javac', '-version'], text=True).strip(),
                    python=platform.python_version(), platform=platform.machine(),
                    modules={p: importlib.metadata.version(p) for p in ['pydot', 'networkx', 'pyparsing']},
                    pinned=LOCK, joern_jars=len(jars), joern_classpath=stable([(p.name, locked[p.name]) for p in jars]),
                    sources={k: source_id(src) for k, src in [('fixture', fixture / 'app'), ('release', work / 'release')]},
                    fixture=source_id(fixture), oracle=digest(HERE / 'Oracle.java'),
                    local={p.name: digest(p) for p in local + [work / 'control.jar']})
    save(work / 'metadata.json', metadata)
    return jars, dict(fixture=local, release=deps), [driver, app, *local]


def run(work):
    assert not ROOT.is_relative_to(work) and not work.is_relative_to(ROOT)
    assert not any(c in str(work) for c in ',:')
    for var in ['JAVASRC_FETCH_DEPENDENCIES', 'JAVASRC_JDK_PATH', 'JAVASRC_ENABLE_VERBOSE_TYPE_LOGGING', 'CLASSPATH']:
        os.environ.pop(var, None)
    os.environ['PYTHONHASHSEED'] = '0'
    jars, deps, runtime = prepare(work)
    matrix(work, jars, deps, runtime, DATA)
    layout(work)


def layout(work):
    """Paired follow-up with the same calls assigned to locals before the return."""
    src = work / 'assigned'
    shutil.copytree(HERE / 'fixture/app', src)
    entry = src / 'demo/Entry.java'
    lines = entry.read_text().splitlines()
    start = lines.index('        return new String[] {')
    end = lines.index('        };', start)
    lines[start] = ''
    variables = []
    for i in range(start + 1, end):
        expression, tag = lines[i].split('//')
        name = f'v{i}'
        variables.append(name)
        lines[i] = f'        String {name} = {expression.strip().rstrip(",")}; //{tag}'
    lines[end] = '        return new String[] {' + ', '.join(variables) + '};'
    entry.write_text(chr(10).join(lines) + chr(10))
    metadata = json.loads((work / 'metadata.json').read_text())
    metadata['sources']['assigned'] = source_id(src)
    save(work / 'metadata.json', metadata)
    local = [work / 'api.jar', work / 'support.jar']
    app = compile_src(work, 'assigned', src, local)
    jars = (work / 'joern.cp').read_text().strip().split(os.pathsep)
    matrix(work, jars, {'assigned': local}, [work / 'driver-classes', app, *local], ['assigned'])


def matrix(work, jars, deps, runtime, datasets):
    launcher = [*JAVA, '-cp', classpath(jars)]
    order = [(ds, mode) for mode in MODES for ds in datasets]
    for rep, cases in enumerate([order, order[::-1]], 1):
        for ds, mode in cases:
            print(rep, ds, mode, flush=True)
            folder = work / f'{rep}-{ds}-{mode}'
            folder.mkdir()
            (folder / 'services').mkdir()
            src = HERE / 'fixture/app' if ds == 'fixture' else work / ds
            selected = {'none': [], 'decoy': [work / 'control.jar'], 'full': deps[ds]}[mode]
            assert source_id(src) == json.loads((work / 'metadata.json').read_text())['sources'][ds]
            costs = {}
            costs['javac'] = measure(folder, 'oracle', [*JAVA, '-cp', work / 'oracle', 'Oracle', src,
                                                       classpath(selected or [work / 'empty']), work / 'empty'])
            if ds != 'release' and mode == 'full':
                costs['witness'] = measure(folder, 'witness', [*JAVA, '-cp', classpath(runtime), 'Run'])
            opts = ['--inference-jar-paths', ','.join(map(str, selected))] if selected else []
            costs['parse'] = measure(folder, 'parse', [*launcher, FRONT, src, '-o', 'cpg.bin',
                                                       '--report-json-file', 'scan.json', *opts])
            costs['export'] = measure(folder, 'export', [*launcher, EXPORT, 'cpg.bin', '--repr', 'all',
                                                         '--format', 'dot', '--out', 'services/sample'])
            dot = folder / 'services/sample/export.dot'
            original = digest(dot)
            costs['builder'] = measure(folder, 'builder', [sys.executable, ROOT / 'builder.py', '--services-dir',
                                                          'services', '--output-dir', 'result', '--service', 'sample'])
            assert original == digest(dot)
            summary = json.loads((folder / 'result/sample/summary.json').read_text())
            assert not summary['entrypoints_error']
            save(folder / 'run.json', dict(cost=costs, dot=original, bytes=dot.stat().st_size,
                                           order=cases.index((ds, mode)) + 1, jars=[p.name for p in selected]))


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve())
