"""Opt-in direct policy for the two published label calls, on temporary copies."""
import importlib
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from inputs import BASE, ROOT, check, digest, read


def install(work):
    # Source matched by commit, never patch working-tree eval or the user's checkout.
    src = subprocess.check_output(['git', 'show', BASE + ':eval/metrics.py'], cwd=ROOT)
    check(src == (ROOT / 'eval/metrics.py').read_bytes() and
          digest(src) == '9efb840aee18f47cc98f0e95c872721f1dec8aebea42edd625f9c3d6a279ded1',
          'wrong evaluation entry point')
    (work / 'eval').mkdir()
    (work / 'eval/metrics.py').write_bytes(src)
    (work / 'baseline.py').write_bytes(src)
    for pin, names in [('B', ('labels.py', 'retrieval.py')),
                       ('J', ('align.py', 'blind.py', 'common.py')),
                       ('AH', ('java_labels.py', 'projection.py', 'integration.patch'))]:
        for name in names:
            (work / name).write_bytes(read(pin, name))
    for module in ('labels', 'align'):
        (work / ('original_' + module + '.py')).write_bytes((work / (module + '.py')).read_bytes())
    for options in (['--check'], []):
        subprocess.run(['git', 'apply', *options, 'integration.patch'], cwd=work, check=True)

    def replace(name, old, new):
        path = work / name
        code = path.read_text()
        check(code.count(old) == 1, 'entry point drift')
        path.write_text(code.replace(old, new))
    replace('labels.py', 'def truth(archive, diff, universe):',
            'def truth(archive, diff, universe, *, mapper=None):\n'
            '    if mapper is not None:\n'
            '        return mapper(archive, diff, universe)')
    replace('align.py', 'def map_old(jar, patch, universe):',
            'def map_old(jar, patch, universe, *, mapper=None):')
    replace('align.py', "join(reverse), universe)", "join(reverse), universe, mapper=mapper)")
    replace('align.py', 'assert checks and labels',
            'assert checks and (labels or mapper is not None)')
    return {f.relative_to(work).as_posix(): digest(f.read_bytes()) for f in sorted(work.rglob('*.py'))}


def baseline(group, *args):
    """Run the exact unmodified originals, also for J's lazy labels import."""
    original = importlib.import_module('original_labels')
    if group == 'B':
        return original.truth(*args)
    import original_align
    patched = sys.modules['labels']
    sys.modules['labels'] = original
    try:
        return original_align.map_old(*args)
    finally:
        sys.modules['labels'] = patched


def restored(archive, diff):
    """Apply a reverse B diff backwards, allowing J's exact context relocation."""
    from labels import hunks, locate
    from retrieval import decode
    chunks = re.split(r'^@@ ', diff, flags=re.MULTILINE)[1:]
    blocks, before, after = {}, {}, {}
    with ZipFile(archive) as z:
        lookup = {name.partition('/')[2]: name for name in z.namelist()}
        for chunk, (p, pos, old, _, _) in zip(chunks, hunks(diff), strict=True):
            check(p.startswith(('src/main/java/', 'src/java/')) and '..' not in p.split('/'),
                  'bad production path')
            src = decode(z.read(lookup[p])).replace('\r\n', '\n')
            before[p] = src
            lines = src.split('\n')
            offset = locate(lines, pos, old)
            check(sum(lines[i:i+len(old)] == old for i in range(len(lines))
                      if lines[i] == old[0]) == 1, 'nonunique context')
            head, *body = chunk.split('\n')
            n = int(re.match(r'-\d+(?:,(\d+))? ', head).group(1) or 1)
            new = []
            seen = 0
            for line in body:
                if len(new) == n and seen == len(old):
                    break
                check(line and line[0] in ' +-\\', 'invalid hunk')
                if line[0] in ' -':
                    new.append(line[1:].removesuffix('\r'))
                seen += int(line[0] in ' +')
            check(len(new) == n and seen == len(old), 'short hunk')
            blocks.setdefault(p, []).append((offset, offset + len(old), new))
    for p, edits in blocks.items():
        lines = before[p].split('\n')
        stop = len(lines)
        for i, j, new in sorted(edits, reverse=True):
            check(j <= stop, 'overlap')
            lines[i:j] = new
            stop = i
        after[p] = '\n'.join(lines)
    return before, after


def key(d):
    name = d['name'] if d['name'] != '<init>' else d['owner'].rsplit('.', 1)[-1].split('$')[-1]
    return (d['path'], d['span'][2], name)


def direct(archive, diff, universe):
    from projection import project
    before, after = restored(archive, diff)
    with TemporaryDirectory(dir='.') as tmp:
        dirs = [Path(tmp) / s for s in ('before', 'after')]
        for root, mapping in zip(dirs, (before, after)):
            for path, data in mapping.items():
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(data)
        proc = subprocess.run([sys.executable, '-B', 'java_labels.py', *dirs],
                              stdout=subprocess.PIPE)
        mapping = json.loads(proc.stdout)
        check(proc.returncode == (2 if mapping['errors'] else 0), 'mapper failed')
    status, groups = project(mapping, 'direct')
    wanted = {item for group in groups for item in group}
    ids = []
    for d in mapping['declarations']['before']:
        if d['id'] in wanted:
            idx, = [i for i, u in enumerate(universe) if (u[0], u[2], u[5]) == key(d)
                    and u[1] == d['span'][0] and u[4] == d['owner']]
            ids.append(idx)
    check(len(set(ids)) == len(ids) == len(wanted), 'unresolved old ID')
    return sorted(ids), dict(status=status, mapping=mapping)


def verified(detail, before, after):
    mapping = detail['mapping']
    check({f['path'] for f in mapping['files']} == set(before) == set(after), 'scope changed')
    for f in mapping['files']:
        for side, data in [('before', before), ('after', after)]:
            check(f[side + '_sha256'] == digest(data[f['path']].encode()),
                  'patch reconstruction mismatch')
    return mapping
