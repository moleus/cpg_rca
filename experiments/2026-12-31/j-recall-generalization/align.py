"""Checked mapping from ordinary Jira forward patches to B's reverse format."""
import re
from functools import lru_cache
from zipfile import ZipFile

from common import P, Exclude, canonical, date, read, sha, source, versions
from blind import as_project

HEADER = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@')
NON_PRODUCTION = re.compile(r'(?:^|/)(?:test|tests|test-framework|examples?|docs?|'
                            r'benchmark|testdata|test-framework-src|src-test|'
                            r'demo|javadoc|samples?)(?:/|$)', re.I)


def filename(header):
    return header[4:].split('\t')[0].split(' (revision ')[0].strip().replace('\\', '/')


def parts(text):
    """Parse each file and hunk once. Never treat +/- lines inside hunks as headers."""
    rows = text.replace('\r\n', '\n').split('\n')
    i = 0
    pair = None
    count = 0
    while i < len(rows):
        line = rows[i]
        i += 1
        if line.startswith(('diff --git ', 'Index: ', '--- ')):
            if pair and count == 0:
                raise Exclude('empty_java_diff')
            pair = None
            if line.startswith('--- ') and i < len(rows) and rows[i].startswith('+++ '):
                left, right = filename(line), filename(rows[i])
                i += 1
                relevant = [x for x in (left, right)
                            if x.endswith('.java') and not NON_PRODUCTION.search(x)]
                if relevant:
                    if len(relevant) != 2:
                        raise Exclude('production_add_remove')
                    pair = (left, right)
                    count = 0
            elif line.startswith('--- ') and '.java' in line:
                raise Exclude('unsupported_header')
            continue
        if line.startswith(('rename from ', 'rename to ', 'Binary files ')) and '.java' in line:
            raise Exclude('unsupported_java_change')
        if not line.startswith('@@'):
            continue
        m = HEADER.match(line)
        if not m:
            raise Exclude('invalid_header')
        old, nold, new, nnew = m.groups()
        neg, pos = int(nold or 1), int(nnew or 1)
        reverse = [f'@@ -{new},{pos} +{old},{neg} @@']
        after = []
        while neg or pos:
            if i == len(rows) or not rows[i]:
                raise Exclude('malformed_hunk')
            s = rows[i]
            i += 1
            if s.startswith('\\ No newline'):
                continue
            if s[0] not in ' +-':
                raise Exclude('malformed_hunk')
            if s[0] != '+':
                neg -= 1
            if s[0] != '-':
                pos -= 1
                after.append(s[1:])
            if min(neg, pos) < 0:
                raise Exclude('malformed_hunk')
            reverse.append({'-': '+', '+': '-', ' ': ' '}[s[0]] + s[1:])
        if pair:
            count += 1
            yield pair, reverse, after
    if pair and count == 0:
        raise Exclude('empty_java_diff')


def matches(lines, context):
    if not context:
        return 0
    return sum(s == context[0] and lines[i:i+len(context)] == context
               for i, s in enumerate(lines))


def resolve(path, members):
    hits = [x for x in members if ('/' + path).endswith('/' + x)]
    if len(hits) != 1:
        raise Exclude('file_missing_or_ambiguous')
    return hits[0]


def lines(archive, name):
    from retrieval import decode
    return decode(archive.read(name)).replace('\r\n', '\n').split('\n')


def map_old(jar, patch, universe):
    from labels import hunks, truth, Rejected
    from retrieval import decode
    reverse, checks = [], []
    with ZipFile(jar) as z:
        members = {n for n in z.namelist() if n.endswith('.java')}
        for (old, new), rev, after in parts(decode(patch)):
            name = resolve(old, members)
            if resolve(new, members) != name:
                raise Exclude('renamed_source')
            converted = '\n'.join(['+++ b/src/main/java/' + name] + rev)
            try:
                ((_, _, before, edits, gaps),) = hunks(converted)
            except Rejected as e:
                raise Exclude(str(e)) from e
            current = lines(z, name)
            if matches(current, before) != 1:
                raise Exclude('old_nonunique_or_missing')
            if edits or gaps:
                checks.append((name, before, after, matches(current, after)))
            reverse.append(converted)
    if not reverse:
        raise Exclude('no_production_java_diff')
    try:
        labels, detail = truth(as_project(jar), '\n'.join(reverse), universe)
    except Rejected as e:
        raise Exclude(str(e)) from e
    assert checks and labels
    return labels, detail, checks


def confirm(jar, checks):
    with ZipFile(jar) as z:
        for name, old, new, in_old in checks:
            if name not in z.namelist():
                raise Exclude('later_missing_file')
            updated = lines(z, name)
            if in_old or matches(updated, old) or matches(updated, new) != 1:
                raise Exclude('no_unique_transition')


@lru_cache(4)
def universe(digest):
    ms = read(P / (digest + '.universe.json'))
    assert sha(canonical(ms)) == digest
    return ms


def assess(row):
    """Only universe, digest, snapshot and chronology enter label generation."""
    code = row['id']
    audit = read(P / (code + '.audit.json'))
    a = dict(id=code, status=audit['status'])
    if a['status'] != 'read':
        return a
    assert date(row['source']['published']) < date(row['opened']) < date(
        audit['attached']) <= date(audit['resolved'])
    patch = (P / (code + '.diff')).read_bytes()
    assert sha(patch) == audit['sha256']
    c = row['coord']
    jar, meta = source(c, row['version'])
    assert row['source'] == meta
    try:
        targets, details, checks = map_old(jar, patch, universe(row['universe']))
    except Exclude as e:
        return dict(id=code, status=str(e))
    a.update(status='proposal', targets=targets, details=details,
             patch_sha=audit['sha256'], attached=audit['attached'], resolved=audit['resolved'])
    try:
        if 'version_error' in audit:
            raise Exclude(audit['version_error'])
        eligible = [v for v in versions(c) if v[2] in audit['versions']
                    and v[0] > date(audit['resolved'])]
        if not eligible:
            raise Exclude('no_later_fix_release')
        listed, _, ver = min(eligible)
        later, meta = source(c, ver)
        a.update(later=meta, listed=listed.isoformat(), version=ver)
        if date(meta['published']) <= date(audit['resolved']):
            raise Exclude('nonfuture_release')
        confirm(later, checks)
        a.update(status='confirmed')
    except Exclude as e:
        a['reason'] = str(e)
    return a


def run():
    from evidence import ledger
    results = []
    for row in ledger():
        if row['status'] == 'ranked':
            a = assess(row)
            results.append(a)
    from common import save
    save(P / 'labels.json', results)
    print('Evaluation pass complete', len(results), sha(canonical(results)))


if __name__ == '__main__':
    run()
