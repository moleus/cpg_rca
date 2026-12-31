"""Reproduce B.truth and J.map_old. Keep only the original production edits."""
from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

from inputs import bpatches, check, digest, panel, read, rows
import bridge
import align
import blind
import labels
import retrieval


@dataclass
class Case:
    group: str
    row: dict
    before: dict
    after: dict
    prior: list
    transition: dict
    direct: list
    mapping: dict

    @property
    def key(self):
        return self.row.get('case', self.row.get('id'))


def identities(universe, targets):
    # Stable within the same old file. Column-free keys require uniqueness.
    def key(row):
        return (row[0], row[2], row[5])
    result = [key(universe[i]) for i in targets]
    for k in result:
        check(sum(key(d) == k for d in universe) == 1, 'nonunique old declaration')
    return result


def unidiff(patch):
    """The two sides of each Defects4J hunk (fixed -> old)."""
    for part in patch.split('\n@@ ')[1:]:
        head, *body = part.splitlines()
        m = re.match(r'-(\d+),(\d+) \+(\d+),(\d+) @@', head)
        new, nnew, old, nold = map(int, m.groups())
        earlier = [s[1:] for s in body if s.startswith((' ', '+'))]
        later = [s[1:] for s in body if s.startswith((' ', '-'))]
        check((len(earlier), len(later)) == (nold, nnew), 'truncated B hunk')
        yield (old, earlier), (new, later)


def excerpt(case, patch, meta, side):
    # Preserve hunk lines and coordinates. Only fill syntax outside the fragments.
    # No classpath or guessed imports for the two serialization methods.
    path, = meta['files']
    file = meta['files'][path]
    check(file['upstream_old_equals_isolated'] and file['isolated_matches_header']
          and all(x == 'exact' for x in file['strict_old_context']), 'unverified Q context')
    body = {1: 'class ' + Path(path).stem + ' {'}
    refs = {ref for e in file['edits'] for ref in e[['old', 'new'][side]]}
    spans = [tuple(map(int, ref.split('@')[1].split('-'))) for ref in refs]
    if case == 'Compress15':
        body[648] = 'boolean equals(Object other) {'
    if case == 'Compress30':
        body[152] = 'int read(byte[] b, int offs, int len) {'
    for pair in unidiff(patch):
        offset, lines = pair[side]
        (lo, hi), = [(a, b) for a, b in spans if a <= offset and offset+len(lines)-1 <= b]
        for i, line in enumerate(lines, offset):
            check(i not in body, 'overlapping fragments')
            body[i] = line
        check(hi not in body and lo in body, 'incomplete wrapper')
        body[hi] = '; }' if case == 'Compress15' else '}'
    body[max(body)+1] = '}'
    return {path: '\n'.join(body.get(i, '') for i in range(1, max(body)+1)) + '\n'}


def b_cases(cache):
    snapshots = json.loads(read('Q', 'results/snapshots.json'))
    for case, patch in bpatches(cache, False).items():
        meta = snapshots[case]
        check(meta['patch_sha256'] == digest(patch.encode()), 'Q patch mismatch')
        row, = [r for r in rows('B') if r['case'] == meta['paired_key']]
        before, after = [excerpt(case, patch, meta, side) for side in range(2)]
        buf = BytesIO()
        with ZipFile(buf, 'w') as archive:
            for path, data in before.items():
                archive.writestr('excerpt/' + path, data)
        ms, info = retrieval.corpus(buf)
        universe = [m.identity() for m in ms]
        ids, detail = bridge.baseline('B', buf, patch, universe)
        check((ids, detail) == labels.truth(buf, patch, universe), 'default B changed')
        check(info['unparsed'] == detail['relocated'] == 0 and
              len(ids) == int(row['n_gold']) == meta['old_targets'] and
              bool(detail['insertions']) == bool(int(row['has_gap'])), 'B prior changed')
        expected = {s for f in meta['files'].values() for e in f['edits'] for s in e['old']}
        check({(s.split('#')[1].split('(')[0], s.split('@')[1]) for s in expected} ==
              {(ms[i].name, f'{ms[i].start}-{ms[i].end}') for i in ids}, 'Q span mismatch')
        mapped, detail = labels.truth(buf, patch, universe, mapper=bridge.direct)
        yield Case('B', row, before, after, identities(universe, ids), {},
                   identities(universe, mapped), bridge.verified(detail, before, after))


def checked_jar(cache, meta):
    path = cache / (meta['sha256'] + '.jar')
    check(digest(path.read_bytes()) == meta['sha256'], 'J jar drift')
    with ZipFile(path) as z:
        members = z.namelist()
        check(len(members) == len(set(members)) and
              sum(i.file_size for i in z.infolist()) < 100_000_000, 'invalid archive')
    return path


def sources(old, new, patch):
    # Validate both sides against licensed release files. Isolate only the J
    # patch in old coordinates to avoid including unrelated release changes.
    changes = defaultdict(list)
    before, after, transition = {}, {}, {}
    with ZipFile(old) as z, ZipFile(new) as later:
        members = {n for n in z.namelist() if n.endswith('.java')}
        for pair, rev, fresh in align.parts(retrieval.decode(patch)):
            name = align.resolve(pair[0], members)
            check(align.resolve(pair[1], members) == name and '..' not in name.split('/')
                  and not name.startswith('/'), 'path mismatch')
            path = 'src/main/java/' + name
            prev = retrieval.decode(z.read(name)).replace('\r\n', '\n')
            post = retrieval.decode(later.read(name)).replace('\r\n', '\n')
            for src in (prev, post):
                check('Apache License, Version 2.0' in ' '.join(src[:1800].split()), 'missing license')
            left = [s[1:] for s in rev[1:] if s.startswith((' ', '+'))]
            right = [s[1:] for s in rev[1:] if s.startswith((' ', '-'))]
            lines = prev.split('\n')
            check(right == fresh and align.matches(lines, left) == 1, 'old context drift')
            at, = [i for i, line in enumerate(lines) if line == left[0] and lines[i:i+len(left)] == left]
            before[path], transition[path] = prev, post
            changes[path].append((at, at + len(left), right))
        for path, blocks in changes.items():
            lines = before[path].split('\n')
            limit = len(lines)
            for start, stop, right in sorted(blocks, reverse=True):
                check(stop <= limit, 'overlapping patch')
                lines[start:stop] = right
                limit = start
            after[path] = '\n'.join(lines)
    return before, after, transition


def j_cases(cache):
    catalog, selected = panel()
    for r, old, new, _ in selected:
        early, late = (checked_jar(cache, catalog[x]) for x in (old, new))
        patch = (cache / (r['id'] + '.diff')).read_bytes()
        before, after, transition = sources(early, late, patch)
        methods, info = retrieval.corpus(blind.as_project(early))
        check(all(int(r[k]) == v for k, v in info.items()), 'J candidate count drift')
        universe = [m.identity() for m in methods]
        ids, detail, checks = bridge.baseline('J', early, patch, universe)
        check((ids, detail, checks) == align.map_old(early, patch, universe), 'default J changed')
        align.confirm(late, checks)
        check(len(ids) == int(r['targets']) and ids == sorted(set(ids))
              and all(int(r[k]) == v for k, v in detail.items()), 'J prior mismatch')
        mapped, detail, checks2 = align.map_old(early, patch, universe, mapper=bridge.direct)
        check(checks == checks2, 'transition checks changed')
        yield Case('J', r, before, after, identities(universe, ids), transition,
                   identities(universe, mapped), bridge.verified(detail, before, after))
