"""Evaluation-only mapping of Defects4J fixed -> buggy unified diffs."""
from collections import defaultdict
import re
from zipfile import ZipFile
from retrieval import decode


class Rejected(ValueError):
    pass


def hunks(text):
    """Yield the buggy-side coordinate, context, changed lines and insertion gaps."""
    rows = iter(text.split('\n'))
    path = None
    for row in rows:
        if row.startswith('diff --git '):
            path = None
        if row.startswith('+++ '):
            path = row[4:].split('\t',1)[0].removeprefix('b/')
        if not row.startswith('@@ '):
            continue
        header = re.match(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', row)
        if not header or not path:
            raise Rejected('invalid_header')
        _, neg, start, pos = header.groups()
        neg, pos = int(neg or 1), int(pos or 1)
        block = []
        context, edits, gaps = [], [], []

        def flush():
            changed = [idx for sign, idx, s in block if sign == '+' and code(s)]
            edits.extend(changed)
            if not changed and any(sign == '-' and code(s) for sign, idx, s in block):
                gaps.append(block[0][1])
            block.clear()

        while neg or pos:
            line = next(rows, None)
            if not line or line[0] not in ' +-\\':
                raise Rejected('malformed_hunk')
            if line.startswith('\\'):
                continue
            sign, src = line[0], line[1:].removesuffix('\r')
            if sign == ' ':
                flush()
            else:
                block.append((sign, len(context), src))
            if sign != '-':
                context.append(src)
                pos -= 1
            if sign != '+':
                neg -= 1
            if min(neg, pos) < 0:
                raise Rejected('invalid_hunk_size')
        flush()
        yield path, int(start)-1, context, edits, gaps


def code(text):
    s = text.strip()
    return bool(s and not s.startswith(('//','*','/*')))


def locate(lines, pos, context):
    size = len(context)
    if not size:
        raise Rejected('empty_buggy_context')
    if pos >= 0 and lines[pos:pos+size] == context:
        return pos
    hits = [i for i,line in enumerate(lines) if line == context[0] and lines[i:i+size] == context]
    if len(hits) != 1:
        raise Rejected('nonunique_or_missing_context')
    return hits[0]


def truth(archive, diff, universe):
    byfile = defaultdict(list)
    for i, method in enumerate(universe):
        path, first, last = method[:3]
        byfile[path].append((first, last, i))

    def resolve(path, line):
        spans = sorted((end-start, i) for start,end,i in byfile[path] if start <= line <= end)
        if not spans:
            raise Rejected('outside_method')
        if len(spans)>1 and spans[0][0] == spans[1][0]:
            raise Rejected('ambiguous_span')
        return spans[0][1]

    gold = set()
    offsets = gaps_count = count = 0
    with ZipFile(archive) as z:
        lookup = {name.partition('/')[2]:name for name in z.namelist()}
        for path, pos, ctx, edits, gaps in hunks(diff):
            count += 1
            if path not in lookup or path not in byfile:
                raise Rejected('file_outside_index')
            lines = decode(z.read(lookup[path])).replace('\r\n','\n').split('\n')
            offset = locate(lines, pos, ctx)
            offsets += int(offset != pos)
            for i in edits:
                gold.add(resolve(path, offset+i+1))
            for i in gaps:
                gaps_count += 1
                left, right = resolve(path,offset+i), resolve(path,offset+i+1)
                if left != right:
                    raise Rejected('boundary_insertion')
                gold.add(left)
    if not count or not gold:
        raise Rejected('no_method_label')
    return sorted(gold), dict(hunks=count, relocated=offsets, insertions=gaps_count)
