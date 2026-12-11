"""Function-level index and call graph built with Python `ast` only.

Repository code is never imported or executed: files are read as text and parsed.
"""
import ast
import warnings
import os
import re
from collections import defaultdict

import numpy as np

SKIP_DIRS = {'.git', 'tests', 'test', 'docs', 'doc', 'examples', 'example', 'benchmarks', 'asv_bench',
             'scripts', 'tools', 'tutorials', 'node_modules', 'build', 'dist', 'site-packages', '.tox',
             '__pycache__', 'venv', '.venv', 'testing_utils'}
LOG_METHODS = {'debug', 'info', 'warning', 'warn', 'error', 'exception', 'critical', 'fatal', 'log',
               'warning_once', 'report_warning', 'report_error', 'to_screen', 'write_debug', 'write_info'}
SRC_PREFIX = {'src', 'lib', 'python', 'Lib'}
warnings.simplefilter('ignore')
MAX_FILE = 1_500_000
MIN_TEMPLATE = 12

_ID = re.compile(r'[A-Za-z_][A-Za-z0-9_]*')
_CAMEL = re.compile(r'([a-z0-9])([A-Z])')
_FMT = re.compile(r'%%|%\([^)]*\)[-+# 0]*\d*[sdrfi]|%[-+# 0]*\d*(?:\.\d+)?[sdrfxXeEgGci]|\{[^{}]*\}')
STOP = set('''the and for with self cls none true false return import from not are was this that you your have has
had def class try except finally raise pass lambda yield elif else while break continue assert global del
and or in is as if it its be by on at to of an a we can will would should could which when then than
any all one two get set use used using'''.split())
_TOK_CACHE = {}


def tokenize_ident(w):
    r = _TOK_CACHE.get(w)
    if r is None:
        low = w.lower()
        r = []
        if len(low) >= 3 and low not in STOP:
            r.append(low)
        parts = _CAMEL.sub(r'\1 \2', w).replace('_', ' ').lower().split()
        if len(parts) > 1:
            r.extend(p for p in parts if len(p) >= 3 and p not in STOP)
        _TOK_CACHE[w] = r
    return r


def tokenize(text):
    out = []
    for m in _ID.finditer(text):
        out.extend(tokenize_ident(m.group(0)))
    return out


def split_fmt(s):
    return [p for p in _FMT.split(s) if p and p.strip()]


def template_pieces(node):
    """Constant pieces of a message expression, or None when it holds no string constant."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return split_fmt(node.value)
    if isinstance(node, ast.JoinedStr):
        pieces, cur = [], ''
        for v in node.values:
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                cur += v.value
            else:
                if cur.strip():
                    pieces.append(cur)
                cur = ''
        if cur.strip():
            pieces.append(cur)
        return pieces or None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):
        return template_pieces(node.left)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = template_pieces(node.left), template_pieces(node.right)
        if a is None and b is None:
            return None
        return (a or []) + (b or [])
    if isinstance(node, ast.Call):
        f = node.func
        if isinstance(f, ast.Attribute) and f.attr == 'format':
            return template_pieces(f.value)
        if isinstance(f, ast.Name) and f.id in ('_', 'gettext', 'str', 'repr') and len(node.args) == 1:
            return template_pieces(node.args[0])
    return None


def norm(s):
    return re.sub(r'\s+', ' ', s.lower()).strip()


def pieces_ok(pieces):
    return pieces and sum(len(norm(p)) for p in pieces) >= MIN_TEMPLATE


class Index:
    pass


def module_name(rel):
    parts = rel[:-3].split('/')
    if parts[-1] == '__init__':
        parts = parts[:-1]
    return parts


def iter_py(root):
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not d.startswith('.'))
        for fn in sorted(fns):
            if not fn.endswith('.py') or fn.startswith('test_') or fn.endswith('_test.py') or fn in ('conftest.py', 'setup.py'):
                continue
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            try:
                if os.path.islink(p) or os.path.getsize(p) > MAX_FILE:
                    continue
            except OSError:
                continue
            yield rel, p


class FuncCollector:
    def __init__(self, rel, tree):
        self.rel = rel
        self.funcs = []   # dicts
        self.classes = {}  # qual -> bases (short names)
        self.imports = {}
        self._scan_imports(tree)
        self._visit(tree.body, [], None, None)

    def _scan_imports(self, tree):
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.asname:
                        self.imports[a.asname] = ('mod', a.name, 0)
                    else:
                        self.imports[a.name.split('.')[0]] = ('mod', a.name.split('.')[0], 0)
            elif isinstance(node, ast.ImportFrom):
                for a in node.names:
                    self.imports[a.asname or a.name] = ('name', node.module or '', a.name, node.level)

    def _visit(self, body, scope, cls_qual, parent_fn):
        for node in body:
            if isinstance(node, ast.ClassDef):
                q = '.'.join(scope + [node.name])
                bases = []
                for b in node.bases:
                    if isinstance(b, ast.Name):
                        bases.append(b.id)
                    elif isinstance(b, ast.Attribute):
                        bases.append(b.attr)
                self.classes[q] = bases
                self._visit(node.body, scope + [node.name], q, parent_fn)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                q = '.'.join(scope + [node.name])
                rec = self._func(node, q, cls_qual, parent_fn)
                self.funcs.append(rec)
                self._visit(node.body, scope + [node.name], None, len(self.funcs) - 1)
            else:
                # statements that may nest defs (if/try/with/for)
                for fld in ('body', 'orelse', 'finalbody', 'handlers'):
                    sub = getattr(node, fld, None)
                    if isinstance(sub, list) and sub and isinstance(sub[0], ast.AST):
                        if fld == 'handlers':
                            for h in sub:
                                self._visit(h.body, scope, cls_qual, parent_fn)
                        else:
                            self._visit(sub, scope, cls_qual, parent_fn)

    def _func(self, node, q, cls_qual, parent_fn):
        toks, calls, sites = [], [], []
        toks.extend(tokenize(q))
        toks.extend(tokenize(q.split('.')[-1]))  # name weighted twice
        doc = ast.get_docstring(node)
        if doc:
            toks.extend(tokenize(doc[:600]))
        for a in node.args.args + node.args.kwonlyargs:
            toks.extend(tokenize_ident(a.arg))
        stack = list(node.body)
        while stack:
            n = stack.pop()
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                toks.extend(tokenize_ident(n.name))
                continue
            if isinstance(n, ast.Name):
                toks.extend(tokenize_ident(n.id))
            elif isinstance(n, ast.Attribute):
                toks.extend(tokenize_ident(n.attr))
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) <= 200:
                toks.extend(tokenize(n.value))
            if isinstance(n, ast.Call):
                f = n.func
                if isinstance(f, ast.Name):
                    calls.append(('n', None, f.id))
                elif isinstance(f, ast.Attribute):
                    v = f.value
                    if isinstance(v, ast.Name):
                        calls.append(('a', v.id, f.attr))
                    elif isinstance(v, ast.Call) and isinstance(v.func, ast.Name) and v.func.id == 'super':
                        calls.append(('a', 'super', f.attr))
                    else:
                        calls.append(('a', None, f.attr))
                    if f.attr in LOG_METHODS:
                        for arg in n.args[:2]:
                            p = template_pieces(arg)
                            if pieces_ok(p):
                                sites.append(('log', p, None))
                                break
                elif isinstance(f, ast.Name) and f.id in LOG_METHODS:
                    pass
                if isinstance(f, ast.Name) and f.id in LOG_METHODS:
                    for arg in n.args[:2]:
                        p = template_pieces(arg)
                        if pieces_ok(p):
                            sites.append(('log', p, None))
                            break
            elif isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call):
                f = n.exc.func
                exc = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
                for arg in n.exc.args:
                    p = template_pieces(arg)
                    if pieces_ok(p):
                        sites.append(('raise', p, exc))
                        break
            elif isinstance(n, ast.Assert) and n.msg is not None:
                p = template_pieces(n.msg)
                if pieces_ok(p):
                    sites.append(('raise', p, 'AssertionError'))
            stack.extend(ast.iter_child_nodes(n))
        return dict(file=self.rel, qual=q, short=q.split('.')[-1], cls=cls_qual, lo=node.lineno,
                    hi=getattr(node, 'end_lineno', node.lineno), toks=toks, calls=calls, sites=sites,
                    parent=parent_fn)


def build_index(root):
    idx = Index()
    files, parsed = [], {}
    for rel, p in iter_py(root):
        try:
            with open(p, 'rb') as fh:
                src = fh.read().decode('utf-8', 'replace')
            tree = ast.parse(src)
        except (SyntaxError, ValueError, RecursionError, MemoryError):
            continue
        fc = FuncCollector(rel, tree)
        files.append(rel)
        parsed[rel] = fc
    idx.files = files
    file_id = {f: i for i, f in enumerate(files)}
    funcs, fn_of_file = [], {}
    base_of = {}
    for rel in files:
        fc = parsed[rel]
        base = len(funcs)
        base_of[rel] = base
        for r in fc.funcs:
            r['fid'] = len(funcs)
            r['file_id'] = file_id[rel]
            funcs.append(r)
    idx.funcs = funcs
    N = len(funcs)
    # lookup maps
    by_qual = {(r['file'], r['qual']): r['fid'] for r in funcs}
    by_short = defaultdict(list)
    for r in funcs:
        by_short[r['short']].append(r['fid'])
    cls_methods = defaultdict(dict)   # (file, class qual) -> short -> fid
    for r in funcs:
        if r['cls']:
            cls_methods[(r['file'], r['cls'])][r['short']] = r['fid']
    mod_file = {}
    for rel in files:
        parts = module_name(rel)
        mod_file['.'.join(parts)] = rel
        if parts and parts[0] in SRC_PREFIX:
            mod_file['.'.join(parts[1:])] = rel
    idx.by_qual, idx.by_short, idx.file_id = by_qual, by_short, file_id
    # file keys for traceback path matching
    fkey = {}
    for rel in files:
        parts = rel.split('/')
        keys = {rel}
        if parts[0] in SRC_PREFIX:
            keys.add('/'.join(parts[1:]))
        for k in keys:
            fkey.setdefault(k, []).append(rel)
    idx.fkey = fkey
    idx.funcs_in_file = defaultdict(list)
    for r in funcs:
        idx.funcs_in_file[r['file']].append(r['fid'])

    edges = set()
    CAP = 3

    def resolve_name(fc, rel, r, name):
        out = []
        if (rel, name) in by_qual:
            out.append(by_qual[(rel, name)])
        elif (rel, name + '.__init__') in by_qual:
            out.append(by_qual[(rel, name + '.__init__')])
        else:
            imp = fc.imports.get(name)
            if imp and imp[0] == 'name':
                mod = resolve_mod(rel, imp[1], imp[3])
                tf = mod_file.get(mod) if mod is not None else None
                if tf:
                    nm = imp[2]
                    if (tf, nm) in by_qual:
                        out.append(by_qual[(tf, nm)])
                    elif (tf, nm + '.__init__') in by_qual:
                        out.append(by_qual[(tf, nm + '.__init__')])
            if not out:
                c = [x for x in by_short.get(name, []) if funcs[x]['qual'] == name]
                c += [x for x in by_short.get('__init__', []) if funcs[x]['cls'] == name][:0]
                if 0 < len(c) <= CAP:
                    out.extend(c)
        return out

    def resolve_mod(rel, module, level):
        if not level:
            return module
        pkg = rel.split('/')[:-1]
        if level > 1:
            pkg = pkg[:len(pkg) - (level - 1)]
        full = '.'.join(pkg + ([module] if module else []))
        return full

    for rel in files:
        fc = parsed[rel]
        for r in fc.funcs:
            src = r['fid']
            for kind, qual, nm in r['calls']:
                tgt = []
                if kind == 'n':
                    tgt = resolve_name(fc, rel, r, nm)
                else:
                    if qual in ('self', 'cls') or qual == 'super':
                        cq = r['cls']
                        if cq is None and r['parent'] is not None:
                            pr = fc.funcs[r['parent']]
                            cq = pr['cls']
                        if cq is not None:
                            if qual != 'super' and nm in cls_methods.get((rel, cq), {}):
                                tgt = [cls_methods[(rel, cq)][nm]]
                            else:
                                bases = fc.classes.get(cq, [])
                                c = [x for x in by_short.get(nm, []) if funcs[x]['cls'] and funcs[x]['cls'].split('.')[-1] in bases]
                                tgt = c[:CAP]
                        if not tgt:
                            c = by_short.get(nm, [])
                            tgt = c if 0 < len(c) <= CAP else []
                    else:
                        imp = fc.imports.get(qual) if qual else None
                        if imp and imp[0] == 'mod':
                            tf = mod_file.get(imp[1])
                            if tf and (tf, nm) in by_qual:
                                tgt = [by_qual[(tf, nm)]]
                        elif imp and imp[0] == 'name':
                            mod = resolve_mod(rel, imp[1], imp[3])
                            sub = mod_file.get((mod + '.' + imp[2]) if mod else imp[2])
                            if sub and (sub, nm) in by_qual:
                                tgt = [by_qual[(sub, nm)]]
                            else:
                                tf = mod_file.get(mod) if mod is not None else None
                                if tf and (tf, imp[2] + '.' + nm) in by_qual:
                                    tgt = [by_qual[(tf, imp[2] + '.' + nm)]]
                        if not tgt:
                            c = by_short.get(nm, [])
                            tgt = c if 0 < len(c) <= CAP else []
                for t in tgt:
                    if t != src:
                        edges.add((src, t))
            if r['parent'] is not None:
                p = base_of[rel] + r['parent']
                edges.add((p, src))
    idx.edges = np.array(sorted(edges), dtype=np.int64).reshape(-1, 2)
    idx.N = N
    # sites
    sites = []
    for r in funcs:
        for typ, pieces, exc in r['sites']:
            norm_p = [norm(p) for p in pieces if norm(p)]
            sites.append((r['fid'], typ, norm_p, exc, max(norm_p, key=len)))
    idx.sites = sites
    return idx
