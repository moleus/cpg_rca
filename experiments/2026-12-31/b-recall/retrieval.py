"""Ranking only. The inputs are a Java archive and a single report string."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
import math
import re
from time import perf_counter
from zipfile import ZipFile

from tree_sitter import Language, Parser
import tree_sitter_java

JAVA = Parser(Language(tree_sitter_java.language()))
BUDGET = 50
ARMS = ('BM25', 'CF', 'CF_cap', 'CF_anchor', 'CF_anchor_cap')
TYPES = {'class_declaration', 'interface_declaration', 'enum_declaration',
         'record_declaration', 'annotation_type_declaration'}
DECLS = {'method_declaration', 'constructor_declaration'}
WORD = re.compile(r'[A-Za-z0-9_$]+')
SUB = re.compile(r'[A-Z]+(?=[A-Z][a-z]|[^A-Za-z]|$)|[A-Z]?[a-z]+|[0-9]+|[A-Z]+')
LIT = re.compile(r'"([^"\n\\]{12,})"')
REF = re.compile(r'(?<![\w$./])(?:[\w$]+[./])*[\w$]+(?:#[\w$]+)?(?::[0-9]+)?')
STACK = re.compile(r'\b(at\s+)?([\w$]+(?:\.[\w$]+)+)\.([\w$]+|<init>)'
                   r'\s*\(\s*([\w$]+\.java):(\d+)\s*\)')


def tokens(source):
    for word in WORD.findall(source):
        full = word.lower()
        yield full
        for part in SUB.findall(word):
            if part.lower() != full:
                yield part.lower()


@dataclass(frozen=True)
class Method:
    file: str
    start: int
    end: int
    offset: int
    owner: str
    name: str
    tf: Counter
    diagnostics: tuple

    def identity(self):
        return [self.file, self.start, self.end, self.offset, self.owner, self.name]


def decode(raw):
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return raw.decode('latin1')


def diagnostics(node):
    if node.type in TYPES or node.type in DECLS:
        return
    if node.type == 'string_literal':
        match = LIT.fullmatch(node.text.decode())
        if match and len(WORD.findall(match.group(1))) >= 3:
            yield match.group(1)
    else:
        for ch in node.named_children:
            yield from diagnostics(ch)


@lru_cache(maxsize=1024)
def parse(path, raw):
    data = decode(raw).encode('utf-8')
    root = JAVA.parse(data).root_node
    if root.has_error:
        return None
    package = ''
    for child in root.named_children:
        if child.type == 'package_declaration':
            package = child.named_children[-1].text.decode()
            break
    output = []

    def visit(node, owner):
        if node.type in TYPES:
            simple = node.child_by_field_name('name').text.decode()
            owner = owner+'$'+simple if owner else simple
        elif node.type == 'class_body' and node.parent.type == 'object_creation_expression':
            owner += '$anonymous'+str(node.start_byte)
        elif node.type in DECLS and node.child_by_field_name('body') is not None:
            method = node.child_by_field_name('name').text.decode()
            prev = node.prev_named_sibling
            doc = prev.text.decode() if prev and prev.type == 'block_comment' and prev.text.startswith(b'/**') else ''
            body = node.text.decode()
            fqn = (package+'.' if package else '')+owner
            source = ' '.join((path, package, path.split('/')[-1], owner, owner, method, doc, body))
            literals = tuple(diagnostics(node.child_by_field_name('body')))
            output.append(Method(path, node.start_point.row+1, node.end_point.row+1,
                                 node.start_byte, fqn, method, Counter(tokens(source)), literals))
        for child in node.named_children:
            visit(child, owner)

    visit(root, '')
    return tuple(output)


def corpus(archive):
    methods = []
    skipped = files = 0
    with ZipFile(archive) as z:
        for name in sorted(z.namelist()):
            path = name.partition('/')[2]
            if not path.startswith(('src/main/java/', 'src/java/')) or not path.endswith('.java'):
                continue
            files += 1
            extracted = parse(path, z.read(name))
            if extracted is None:
                skipped += 1
            else:
                methods.extend(extracted)
    methods.sort(key=lambda m:(m.file, m.start, m.end, m.offset))
    return methods, {'java_files':files, 'unparsed':skipped, 'methods':len(methods)}


def bm25(ms, query):
    q = sorted(set(tokens(query)))
    lengths = [m.tf.total() for m in ms]
    avg = sum(lengths)/len(ms)
    df = Counter()
    for m in ms:
        df.update(m.tf.keys())
    idf = {t:math.log1p((len(ms)-df[t]+.5)/(df[t]+.5)) for t in q}
    scores = []
    for m, length in zip(ms, lengths):
        norm = 1.2*(.25+.75*length/avg)
        scores.append(sum(idf[t]*tf*2.2/(tf+norm) for t in q if (tf := m.tf.get(t))))
    return sorted(range(len(ms)), key=scores.__getitem__, reverse=True)


def references(ms, query, anchors):
    names, files = defaultdict(list), defaultdict(list)
    for i, m in enumerate(ms):
        owner = m.owner.rsplit('.',1)[-1]
        for alias in {owner, owner.rsplit('$',1)[-1], m.owner, m.owner.replace('$','.')}:
            names[alias].append(i)
        files[m.file.split('/')[-1]].append(i)
    priority = {}
    evidence = defaultdict(set)

    def mark(i, level, what):
        priority[i] = max(priority.get(i,0), level)
        evidence[what].add(i)

    # Consume the entire frame so a qualified class cannot degrade into a
    # basename-only match through the parenthesized filename.
    def frame(match):
        _, owner, method, file, line = match.groups()
        for i in names.get(owner, ()):
            m = ms[i]
            mark(i, 2, 'qualified')
            if anchors and m.file.endswith('/'+file) and (method == m.name or
                    method == '<init>' and owner.split('.')[-1].split('$')[-1] == m.name):
                mark(i, 5 if m.start <= int(line) <= m.end else 4, 'stack')
        return ' '

    rest = STACK.sub(frame, query)
    for match in REF.finditer(rest):
        text, _, line = match.group().partition(':')
        text = text.replace('#','.')
        if text.endswith('.java'):
            if '/' not in text and '.' in text[:-5]:
                text = text[:-5].replace('.', '/') + '.java'
            basename = text.split('/')[-1]
            for i in files.get(basename, ()):
                m = ms[i]
                if not ('/'+m.file).endswith('/'+text):
                    continue
                mark(i, 2 if '/' in text else 1, 'file')
                if anchors and line and m.start <= int(line) <= m.end:
                    mark(i, 5, 'file_line')
            continue
        owner = text.replace('/','.')
        member = None
        if owner not in names:
            owner, _, member = owner.rpartition('.')
        for i in names.get(owner, ()):
            qualified = '.' in owner
            mark(i, 2 if qualified else 1, 'qualified' if qualified else 'class')
            if anchors and member == ms[i].name:
                mark(i, 4 if qualified else 3, 'symbol')
    if anchors:
        for i, m in enumerate(ms):
            if any(lit in query for lit in m.diagnostics):
                mark(i, 3, 'diagnostic')
    return priority, {k:len(v) for k,v in sorted(evidence.items())}


def expand(ms, base, priorities, cap):
    # Stable ties preserve the BM25 order. Cap applies to promotions only.
    groups = Counter()
    choices = iter(sorted((i for i in base if i in priorities),
                          key=priorities.__getitem__, reverse=True))
    ordinary = iter(base)
    output, promoted, used = [], [], set()
    for slot in range(1, BUDGET+1):
        chosen = None
        if slot <= 45 and slot % 3 == 0:
            for i in choices:
                group = (ms[i].file, ms[i].owner)
                if i not in used and (cap is None or groups[group] < cap):
                    chosen = i
                    groups[group] += 1
                    promoted.append(i)
                    break
        if chosen is None:
            chosen = next(i for i in ordinary if i not in used)
        used.add(chosen)
        output.append(chosen)
    assert len(used) == BUDGET
    return output, promoted


def rank(ms, query):
    t = perf_counter()
    base = bm25(ms, query)
    times = {'BM25':(perf_counter()-t)*1000}
    out = {'BM25':base[:BUDGET]}
    promoted = {'BM25':[]}
    evidence = {}
    for arm in ARMS[1:]:
        t = perf_counter()
        priority, evidence[arm] = references(ms, query, 'anchor' in arm)
        out[arm], promoted[arm] = expand(ms, base, priority, 3 if arm.endswith('_cap') else None)
        times[arm] = times['BM25'] + (perf_counter()-t)*1000
    return dict(order=out, promotions=promoted, signals=evidence, ms=times)
