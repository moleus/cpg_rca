"""One local, isolated replay. Run with assertions enabled in a clean virtualenv."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys

import prepare
from prepare import HERE
from language import (CYCLIC, FINITE, H, compare_toys, controls,
                      fingerprint, java_oracle, read, sha)

TREES = ['base', 'up', 'ac', 'an', 'acan']
SERVICES = ['toys', 'parcel', 'relay']


def python(tree, *args, check=True, extra=None):
    env = dict(os.environ, PYTHONHASHSEED='0', MPLCONFIGDIR=str(tree.parent / 'mpl'),
               PYTHONPATH=os.pathsep.join(map(str, [tree, *(extra or [])])))
    proc = sp.run([sys.executable, '-B', *args], cwd=tree, env=env,
                  text=True, stdout=sp.PIPE, stderr=sp.STDOUT)
    if proc.returncode and check:
        raise RuntimeError(f'{tree.name} {args}\n{proc.stdout[-4000:]}')
    return proc


def tests(out):
    evidence = {}
    for name in TREES:
        p = python(out / name, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests', check=False)
        (out / (name + '.tests')).write_text(p.stdout)
        if name == 'up':
            # The supplementary historical snapshot lacks the vendored LogSynth package.
            failures = re.findall(r'^ERROR .*::(test_\w+)$', p.stdout, re.M)
            assert '1 skipped' in p.stdout
            if p.returncode:
                assert (p.returncode == 1 and '67 passed' in p.stdout and '2 errors' in p.stdout
                        and 'failed' not in p.stdout and p.stdout.count("No module named 'logsynthfsm'") == 2
                        and sorted(failures) == ['test_full_acceptance', 'test_start_and_terminal_derivation'])
            else:
                assert '69 passed' in p.stdout
            evidence[name] = dict(passed=69 - len(failures), missing_logsynthfsm=failures, skipped=1)
        else:
            assert p.returncode == 0 and '38 passed' in p.stdout, p.stdout
            evidence[name] = dict(passed=38)

    for name, script, count in [
        ('an', HERE / 'stack_checks.py', 15), ('acan', HERE / 'stack_checks.py', 15),
        ('acan', out / 'refs-ac/test_separation.py', 11),
        ('refs-ac', '-m', 13), ('refs-aj', '-m', 8),
    ]:
        args = (['-m', 'unittest', 'test_ac', 'test_results'] if name == 'refs-ac'
                else ['-m', 'unittest', 'test_context.ModelTests'] if name == 'refs-aj' else [script])
        result = python(out / name, *args, extra=[out / 'refs-t']).stdout
        assert f'Ran {count} tests' in result and result.strip().endswith('OK'), result
        evidence[name + '/' + Path(args[-1]).name] = dict(passed=count)
    print('tests', evidence, flush=True)
    return evidence


def files(folder, mask='*.json'):
    return {f.relative_to(folder).as_posix(): sha(f.read_bytes()) for f in sorted(folder.rglob(mask))}


def cli(out, pair):
    name, depth = pair
    label = name + ('' if depth is None else str(depth))
    dest = out / ('cli-' + label)
    opts = [] if depth is None else ['--fsm-stack-depth', str(depth)]
    python(out / name, 'builder.py', '--services-dir', out / 'services', '--service', 'toys',
           '--output-dir', dest, '--flow-max-depth', '10', *opts)
    result = read(dest / 'services_index.json')
    assert result[0]['entrypoints_ok'] == 13 and result[0]['entrypoints_error'] == 0
    return label


def runtime(out, label):
    runs, _ = java_oracle(out)
    smoke = out / 'smoke.csv'
    with smoke.open('w') as stream:
        stream.write('timestamp,service,message\n')
        for i, (_, x) in enumerate(runs['separated'][0]):
            stream.write(f'{1000+i},toys,{x}\n')
    report = out / (label + '.runtime')
    python(out / ('base' if label == 'base' else 'an'), 'runtime_analyzer.py',
           '--artifacts-dir', out / ('cli-' + label), '--logs', smoke,
           '--output', report, '--inject-time', '1000')
    completed = [c for c in read(report)['chains'] if c['status'] == 'completed']
    matches = [''.join(x['message'] for x in c['runtime_logs']) for c in completed
               if c['entrypoint'].startswith('toys.Toys.separated:')]
    return dict(chains=len(completed), separated=matches, exact=matches.count('AXBXD'))


def summarize(out, evidence):
    built = out / 'built'
    for ref, patched in [('base', 'an'), ('ac', 'acan')]:
        assert files(built / ref) == files(built / patched)
    for name in ['base', 'an', 'an8']:
        expected = files(built / name / 'toys')
        actual = files(out / ('cli-' + name) / 'toys')
        assert actual.pop('summary.json') and expected == actual
    summary = dict(tests=evidence, services={}, controls={}, horizon=H,
                   runtime={name: runtime(out, name) for name in ['base', 'an8']},
                   unchanged={name: dict(files=len(files(built / name)), sha256=fingerprint(files(built / name)))
                              for name in ['base', 'ac']})
    assert summary['runtime']['an8']['exact'] == 1
    for service in SERVICES:
        r = read(out / ('base.' + service + '.roots'))
        for name in TREES:
            assert read(out / (name + '.' + service + '.roots')) == r
        summary['services'][service] = dict(**read(out / (service + '.input')),
            detector=len(r['detector']), alternate=len(r['alternate']), structural=len(r['edges']),
            roots_sha256=fingerprint(r))
        if service != 'toys':
            summary['controls'][service] = controls(out, service)
        for label in ['an8', 'acan8']:
            ref = 'ac' if label.startswith('ac') else 'base'
            assert files(built / ref / service, '*.flow.json') == files(built / label / service, '*.flow.json')
    detail = compare_toys(out)
    summary['java'] = {}
    for mode, rows in detail.items():
        stats = dict(states=sum(r['states'] for r in rows.values()), edges=sum(r['edges'] for r in rows.values()),
                     cases_sha256=fingerprint(rows))
        for p in ['text', 'site']:
            stats[p] = dict(exact_finite=sum(rows[n][p]['exact'] for n in FINITE),
                            correlated_extra=rows['correlated'][p]['extra'],
                            **{key: sum(rows[n][p][key] for n in CYCLIC)
                               for key in ['valid', 'extra', 'miss', 'prefixes', 'prefix_extra', 'prefix_miss']})
        summary['java'][mode] = stats
    aj = {k: v for name in ['base', 'up', 'an'] for k, v in read(out / (name + '.aj')).items()}
    assert (aj['up']['grid_normal']['extra'], aj['up']['grid_normal']['missing']) == (111, 84)
    assert [aj['8'][key + '_normal']['exact'] for key in ['grid','recursive','scale']] == [72, 12, 6]
    bench = {k: v for name in ['base', 'up', 'an'] for k, v in read(out / (name + '.bench')).items()}
    dest = out / 'results'
    dest.mkdir(exist_ok=True)
    for key, data in [('summary', summary), ('aj', aj), ('cost', bench)]:
        (dest / (key + '.json')).write_text(json.dumps(data, sort_keys=True, indent=2) + '\n')
    with (dest / 'java.tsv').open('w') as stream:
        writer = csv.writer(stream, delimiter='\t', lineterminator='\n')
        fields = ['states','edges','cuts','warned']
        metrics = ['valid','extra','miss','prefixes','prefix_extra','prefix_miss','hits','runs','exact','pairs','digest']
        writer.writerow(['mode','case','projection',*fields,*metrics,'shortest_differences'])
        for mode, rows in detail.items():
            for case, row in sorted(rows.items()):
                for p in ['site','text']:
                    entry = row[p]
                    writer.writerow([mode,case,p,*[row[f] for f in fields],*[entry.get(f,'') for f in metrics],
                                     json.dumps(entry.get('witness', {}), sort_keys=True)])
    print('artifacts', dest, files(dest, '*'))


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path, help='fresh output directory')
    parser.add_argument('--repo', type=Path, default=HERE.parents[2])
    parser.add_argument('--dot', type=Path, help='reuse directory with export.dot and native.tsv from an earlier run')
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir()
    prepare.stage(args.repo.resolve(), out)
    prepare.java(out, args.dot)
    print('Java controls matched, parsing graphs', flush=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda s: python(out / 'base', HERE / 'inputs.py', s), SERVICES))
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(cli, out, p) for p in [('base', None), ('an', None), ('an', 8)]]
        evidence = tests(out)
        for job in jobs:
            print('CLI', job.result(), flush=True)
    for name in TREES:
        print(python(out / name, HERE / 'worker.py', 'build').stdout.strip(), flush=True)
    for name in ['base', 'up', 'an']:
        python(out / name, HERE / 'worker.py', 'measure')
    summarize(out, evidence)


if __name__ == '__main__':
    main()
