"""Proof of causes: one place of the graph code is changed in a copy, then the program of the hole must pass. A probe is not a proposed correction: some
of them lose precision or repair only this program. The changes are for the code of commit 19a5dc8, which the script takes from git.

usage: soundness_probes.py [PROGRAM ...]
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT = "19a5dc8"

# hole, programs, check, [(file, old text, new text)]
PROBES = [
    ('S1', '300', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            if call:\n                self.conditions(c, call.ctrl, step, True)\n',
         '            if call:\n                self.conditions(c, call.ctrl, step, True)\n                for j in self.facts(c).calls:\n                    self.failure(c, j, step, True)\n'),
    ]),
    ('S1', '301,303', 'check_cases.py', [
        ('flow/flowgraph.py',
         '    def go_R(self, cost, mid):\n        F = self.facts(mid)\n',
         '    def go_R(self, cost, mid):\n        F = self.facts(mid)\n        for j in F.calls:\n            self.failure(mid, j, cost, False)\n'),
    ]),
    ('S1', '302', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            if place[0] == "F" and not self.static_initializer(m):\n',
         '            for j in self.facts(m).calls:\n                self.failure(m, j, cost + extra, True)\n            if place[0] == "F" and not self.static_initializer(m):\n'),
    ]),
    ('S1', '311', 'check_cases.py', [
        ('flow/flowgraph.py',
         'if not line or c.line < line:\n                self.failure',
         'if True:\n                self.failure'),
    ]),
    ('S2', '304', 'check_cases.py', [
        ('flow/flowgraph.py',
         'bool(F.throws) or any(',
         'bool(F.throws) or bool(F.calls) or any('),
        ('flow/flowgraph.py',
         '        for i in F.calls:\n            self.failure(mid, i, cost, False)',
         '        for i in F.calls:\n            self.failure(mid, i, cost, False)\n            self.push(("C", mid, i, False), cost)'),
    ]),
    ('S2', '305', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        self.push(("E", mid), cost)\n\n    def atoms',
         '        for i in F.calls:\n            self.push(("C", mid, i, True), cost)\n        self.push(("E", mid), cost)\n\n    def atoms'),
    ]),
    ('S3', '308', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        if t not in self.raise_memo:\n            self.raise_memo[t] = False\n            F = self.facts(t)\n            self.raise_memo[t] = bool(F.throws) or any(self.raises(u) for i in F.calls for u in self.targets(t, i)[:8])',
         '        if t not in self.raise_memo:\n            seen, stack = {t}, [t]\n            while stack:\n                x = stack.pop()\n                if self.facts(x).throws:\n                    self.raise_memo[t] = True\n                    return True\n                for i in self.facts(x).calls:\n                    for u in self.targets(x, i):\n                        if u not in seen:\n                            seen.add(u); stack.append(u)\n            self.raise_memo[t] = False'),
    ]),
    ('S3', '309', 'check_cases.py', [
        ('flow/flowfacts.py',
         'if t == "throw_statement" and not self.lambdas:',
         'if t == "throw_statement":'),
    ]),
    ('S3', '310', 'check_cases.py', [
        ('flow/flowgraph.py',
         'bool(F.throws) or any(self.raises(u) for i in F.calls for u in self.targets(t, i)[:8])',
         'bool(F.throws) or any(self.raises(u) for i in F.calls for u in self.targets(t, i)[:8]) or any(self.raises(u) for u in self.implicit.get(t, ()))'),
        ('flow/flowgraph.py',
         '    def go_X(self, cost, mid):\n',
         '    def go_X(self, cost, mid):\n        for u in self.implicit.get(mid, ()):\n            self.push(("X", u), cost)\n'),
    ]),
    ('S4', '399', 'check_cases.py', [
        ('flow/flowfacts.py',
         'self.visit(c.child_by_field_name("body"), merge(ctrl, (k,)))',
         'self.visit(c.child_by_field_name("body"), merge(merge(ctrl, guards), (k,)))'),
    ]),
    ('S4', '397', 'check_cases.py', [
        ('flow/flowgraph.py',
         '                        self.push(("C", mid, i, up), cost + STEP["raise"])',
         '                        self.push(("C", mid, i, up), cost + STEP["raise"])\n                        self.conditions(mid, self.facts(mid).calls[i].ctrl, cost, up)'),
    ]),
    ('S5', '312,313', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            if call:\n                self.conditions(c, call.ctrl, step, True)\n',
         '            if call:\n                self.conditions(c, call.ctrl, step, True)\n                self.atoms(c, call.recv, step, True)\n'),
    ]),
    ('S5', '314', 'check_cases.py', [
        ('flow/flowgraph.py',
         'self.atoms(m, frozenset().union(*c.args), cost + STEP["out"]',
         'self.atoms(m, c.recv.union(*c.args), cost + STEP["out"]'),
    ]),
    ('S6', '394', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        for g in hidden:\n            self.group_callers[g].append((mid, -1))',
         "        self.hidden_ctrl = getattr(self, 'hidden_ctrl', {})\n        self.hidden_ctrl[mid] = tuple(range(len(F.conds)))\n        for g in hidden:\n            self.group_callers[g].append((mid, -1))"),
        ('flow/flowgraph.py',
         '            call = self.facts(c).calls.get(i)\n            if call:',
         '            call = self.facts(c).calls.get(i)\n            if i == -1:\n                self.conditions(c, self.hidden_ctrl.get(c, ()), step, True)\n            if call:'),
    ]),
    ('S7', '327', 'check_cases.py', [
        ('flow/flowgraph.py',
         '                for t in self.targets(mid, a[1]):\n                    self.push(("U", t, a[2]), cost + STEP["call"])',
         '                for t in self.targets(mid, a[1]):\n                    self.push(("U", t, a[2]), cost + STEP["call"])\n                self.atoms(mid, self.facts(mid).calls[a[1]].recv, cost, True)'),
    ]),
    ('S8', '315', 'check_cases.py', [
        ('flow/flowfacts.py',
         '                atoms = atoms | self.uses(left)\n            self.visit(right, ctrl)',
         '                atoms = atoms | self.uses(left) | {("s", self.recv(right))}\n            self.visit(right, ctrl)'),
    ]),
    ('S9', '316', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        name, args, at = self.typed(mid, shape)\n        if not name or name.rstrip',
         '        name, args, at = self.typed(mid, shape)\n        if not name:\n            return self.on_objects("toString")\n        if name.rstrip'),
    ]),
    ('S9', '333,334', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        for a in args:\n            u = self.named(a[0], at, mid) if a[0] else -1\n            out += self.on_objects("toString", u) if u >= 0 else []\n        return out',
         '        return out + (self.on_objects("toString") if args else [])'),
    ]),
    ('S11', '382,383', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        if t >= 0:\n            return self.on_objects("toString", t)',
         '        if t >= 0:\n            return self.on_objects("toString", t) or self.entries(t)'),
        ('flow/flowgraph.py',
         '        out = self.iteration(t) if t >= 0 else',
         '        out = (self.iteration(t) or self.entries(t)) if t >= 0 else'),
    ]),
    ('S12', '369', 'check_cases.py', [
        ('flow/flowgraph.py',
         'KEYED = {"get"',
         'KEYED = {"hashCode", "get"'),
    ]),
    ('S13', '326', 'check_prune.py', [
        ('flow/flowgraph.py',
         'for atoms in [s.atoms for s in F.spots] + F.conds',
         'for atoms in [s.atoms for s in F.spots] + [d.atoms for ds in F.defs.values() for d in ds] + F.conds'),
    ]),
    ('S14', '336,338', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            content = frozenset().union(*c.args)\n',
         '            content = frozenset([("c", i)]).union(*c.args)\n'),
    ]),
    ('S15', '329', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            if c.root and (c.bare or c.name.startswith(MUTATORS)):\n                for p in self.holders',
         '            if c.root:\n                for p in self.holders'),
    ]),
    ('S15', '375', 'check_cases.py', [
        ('flow/flowgraph.py',
         'FILL = {"arraycopy"',
         'FILL = {"swap", "arraycopy"'),
    ]),
    ('S16', '346', 'check_cases.py', [
        ('flow/flowgraph.py',
         'return not c.root and c.where in ("", "^") and c.name != "<init>" and (mid, i) in self.open',
         'return not c.root and (c.where == "^" and c.name == "<init>" and not self.targets(mid, i) or c.where in ("", "^") and c.name != "<init>" and (mid, i) in self.open)'),
        ('flow/flowgraph.py',
         'if self.on_this(mid, i, c) and c.name.startswith(MUTATORS):',
         'if self.on_this(mid, i, c) and (c.name == "<init>" or c.name.startswith(MUTATORS)):'),
        ('flow/flowgraph.py',
         'tid = self.type_of(mid, c.where) if c.where not in ("", "^") else -1\n        else:',
         'tid = self.type_of(mid, c.where) if c.where not in ("", "^") else -1\n        else:'),
    ]),
    ('S17', '320', 'check_cases.py', [
        ('flow/flowgraph.py',
         'PART = ("get"',
         'PART = ("append", "get"'),
    ]),
    ('S18', '319', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        for t in ts[:8]:\n            out |= self.getter(t)\n',
         '        for t in ts[:8]:\n            out |= self.getter(t)\n        for r in (c.roots if c is not None else ()):\n            out |= self.holders(mid, r, depth + 1) if r else set()\n'),
    ]),
    ('S18', '318', 'check_cases.py', [
        ('flow/flowgraph.py',
         'if w.atoms == {("v", name)}:',
         'if w.atoms == {("v", name)} or any(a[0] == "c" and ("v", name) in frozenset().union(*self.facts(t).calls[a[1]].args) for a in w.atoms):'),
    ]),
    ('S20', '342', 'check_cases.py', [
        ('flow/flowfacts.py',
         '        r = self.root(n)\n        return {r} if r else set()',
         '        if n.type == "switch_expression":\n            return {a for a in self.values.get(n.id, ()) if a[0] in "vf"}\n        r = self.root(n)\n        return {r} if r else set()'),
    ]),
    ('S20', '343', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            if c.root and (c.bare or c.name.startswith(MUTATORS)):\n                for p in self.holders(mid, c.root):',
         '            for r in [c.root] if c.root else [a for a in c.recv if a[0] == "v"]:\n                for p in self.holders(mid, r):'),
    ]),
    ('S21', '344', 'check_cases.py', [
        ('flow/flowgraph.py',
         'if len(d.atoms) <= 2 and',
         'if'),
    ]),
    ('S21', '370', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        for t in ts[:8]:\n            out |= self.getter(t)',
         '        for t in ts:\n            out |= self.getter(t)'),
    ]),
    ('S21', '345', 'check_cases.py', [
        ('flow/flowgraph.py',
         'if depth > 4:',
         'if depth > 40:'),
    ]),
    ('S23', '322', 'check_cases.py', [
        ('flow/flowgraph.py',
         'self.atoms(c, args[min(k, len(args) - 1)], step, True)',
         'self.atoms(c, frozenset().union(*args[min(k, len(args) - 1):]), step, True)'),
    ]),
    ('S24', '328', 'check_cases.py', [
        ('flow/flowgraph.py',
         'self.atoms(c, args[min(k, len(args) - 1)], step, True)',
         'self.atoms(c, args[min(k, len(args) - 1)] | self.facts(c).calls[i].recv, step, True)'),
    ]),
    ('S25', '366,367,390', 'check_cases.py', [
        ('flow/flowgraph.py',
         '60 if written else 6',
         '600'),
    ]),
    ('S25', '330', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            t = self.own_field(t, name) if t >= 0 else -1\n            return',
         '            t = self.own_field(t, name) if t >= 0 else next((x for x in range(len(self.s.types)) if name in self.s.type_facts(x)[5]), -1) if not self.typed(mid, recv)[0] else -1\n            return'),
    ]),
    ('S26', '360', 'check_cases.py', [
        ('flow/flowgraph.py',
         '"List": "size indexOf:int contains add remove:boolean", "Map"',
         '"List": "size indexOf:int contains add:boolean", "Map"'),
    ]),
    ('S26', '361', 'check_cases.py', [
        ('flow/flowgraph.py',
         'RECAST = {"map", "flatMap", "mapToObj", "collect", "reduce",',
         'RECAST = {"map", "mapToObj", "collect",'),
    ]),
    ('S26', '362', 'check_cases.py', [
        ('flow/flowgraph.py',
         'RECAST = {"map", "flatMap", "mapToObj", "collect", "reduce",',
         'RECAST = {"map", "mapToObj", "collect",'),
        ('flow/flowgraph.py',
         'if call.name in RECAST:',
         'if call.name == "reduce":\n            return none\n        if call.name in RECAST:'),
    ]),
    ('S26', '363', 'check_cases.py', [
        ('flow/flowgraph.py',
         'return got[1][-1][0], got[1][-1][1], got[2]',
         'return got[1][0][0], got[1][0][1], got[2]'),
    ]),
    ('S26', '395', 'check_cases.py', [
        ('flow/flowgraph.py',
         'RENAMED = {"iterator"',
         'RENAMED = {"_": "", "iterator"'),
        ('flow/flowgraph.py',
         '            if call.name in KEEP and',
         '            if call.name == "entrySet":\n                return "Set", (("Entry", args),), at\n            if call.name in KEEP and'),
    ]),
    ('S26', '368', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        if ts and (mid, i) not in self.open:\n            t = ts[0]\n',
         '        if len({s.m(t)[M_RET] for t in ts}) > 1:\n            return none\n        if ts and (mid, i) not in self.open:\n            t = ts[0]\n'),
    ]),
    ('S26', '364', 'check_cases.py', [
        ('flow/flowgraph.py',
         'pick = args[0] if call.name in ("keySet"',
         'pick = args[0] if call.name in ("nextElement", "keySet"'),
    ]),
    ('S26', '365', 'check_cases.py', [
        ('flow/flowgraph.py',
         '                if given and self.s.resolve_type(up, t) < 0:',
         '                if given and up != "Comparable" and self.s.resolve_type(up, t) < 0:'),
    ]),
    ('S27', '331', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            fit = [m for m, r in ranks.items() if r == best]',
         '            fit = [m for m, r in ranks.items() if r == best or r >= 2]'),
    ]),
    ('S27', '332', 'check_cases.py', [
        ('flow/flowgraph.py',
         '"BigDecimal": "Number"',
         '"BigDecimal": "Number Comparable"'),
    ]),
    ('S28', '337', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        if not name or name in WIDER or name in FINAL:\n            return []\n        out = []',
         '        if not name or name in WIDER:\n            return []\n        out = []'),
    ]),
    ('S29', '349', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            if lib not in COMMON:\n                out.append(self.entry_group(u))',
         '            if lib not in COMMON or lib == "Thread":\n                out.append(self.entry_group(u))'),
    ]),
    ('S30', '348', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        marked = self.parsed[fi][5]\n        return any',
         '        marked = self.parsed[fi][5]\n        return False and any'),
    ]),
    ('S31', '351', 'check_cases.py', [
        ('scale/snapshot.py',
         '        exact, wild = self.imports[fi]\n        if found < 0 and head in exact:',
         '        exact, wild = self.imports[fi]\n        if found < 0 and self.supers[tid]:\n            found = next((x for x in (get(self.binary(s) + "$" + head, -1) for s in self.supers[tid]) if x >= 0), -1)\n        if found < 0 and head in exact:'),
    ]),
    ('S32', '353', 'check_cases.py', [
        ('scale/javafacts.py',
         'binary = f.types[outer][0] + "$" + name if outer >= 0 else name',
         'binary = f.types[outer][0] + "$" + ("%d" % node.start_point[0] if node.parent.type == "block" else "") + name if outer >= 0 else name'),
    ]),
    ('S33', '354', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            for cls in [self.statics[fi][name]] if name in self.statics[fi] else self.static_all[fi]:\n                t = s.type_id.get(cls, -1)\n                if t < 0:',
         '            for cls in [n.rsplit(".", 1)[0] for n, static, wild in s.files[fi][1][1] if static and not wild and n.rsplit(".", 1)[-1] == name] or self.static_all[fi]:\n                t = s.type_id.get(cls, -1)\n                if t >= 0 and not self.suits(mid, c, self.declared(t, name, argc)):\n                    continue\n                if t < 0:'),
    ]),
    ('S34', '398', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        # a type variable fits everything: an exact match with another overload is the better answer\n        return not any(',
         '        return True or not any('),
    ]),
    ('S34', '355', 'check_cases.py', [
        ('flow/flowgraph.py',
         '        if a == b:\n            return True\n        tu, tl',
         '        if a == b and not any(self.s.resolve_type(x, self.s.m_type[upper]) != self.s.resolve_type(x, self.s.m_type[lower]) for x in a):\n            return True\n        tu, tl'),
        ('flow/flowgraph.py',
         '        if a == b:\n            return True\n        if not all(',
         '        if a == b:\n            return False\n        if not all('),
    ]),
    ('S35', '356', 'check_cases.py', [
        ('flow/flowgraph.py',
         '                    if self.takes(m, argc) and not any(',
         '                    if (t == tid or not (self.s.m(m)[M_FLAGS] & 1 << 20)) and self.takes(m, argc) and not any('),
        ('scale/javafacts.py',
         '            out |= F_PUBLIC if',
         '            out |= 1 << 20 if re.search(r"\\bprivate\\b", s) else 0\n            out |= F_PUBLIC if'),
    ]),
    ('S36', '359', 'check_cases.py', [
        ('flow/flowfacts.py',
         'if o.type in ("this", "super"):\n                return "?" + x',
         'if o.type == "this":\n                return "?" + x\n            if o.type == "super":\n                return "." + x + "|^"'),
    ]),
    ('S39', '350', 'check_cases.py', [
        ('scale/javafacts.py',
         '(log|logger|LOG)\\w*$")',
         '(log|logger|LOG)$")'),
    ]),
    ('S41', '116', 'check_prune.py', [
        ('flow/flowfacts.py',
         'CLASS_NAME = re.compile(r"([a-z]\\w*\\.)+[A-Z][\\w$]*")',
         'CLASS_NAME = re.compile(r"([a-z]\\w*\\.)*[A-Z][\\w$]*")'),
    ]),
    ('S42', '378,373', 'check_prune.py', [
        ('flow/prune.py',
         '        new = {home} | load.reads.get(m, set()) | graph.made_in(m)\n',
         "        new = {home} | load.reads.get(m, set()) | graph.made_in(m) | {graph.type_of(m, c.where) for c in graph.facts(m).calls.values() if c.name in ('valueOf', 'values')} - {-1}\n"),
    ]),
    ('S43', '379', 'check_prune.py', [
        ('flow/prune.py',
         '                    for u in graph.tree(t):\n                        create(u)\n                new.update',
         "                    for u in graph.tree(t):\n                        create(u)\n                        front += s.type_methods[u].get('<init>', [])\n                new.update"),
    ]),
    ('S46', '384', 'check_prune.py', [
        ('flow/prune.py',
         '                for u in graph.tree(t):\n                    create(u)\n        if m in graph.revives',
         '                front += graph.construct(t, 0)\n                for u in graph.tree(t):\n                    create(u)\n        if m in graph.revives'),
    ]),
    ('S50', '377', 'check_prune.py', [
        ('flow/flowgraph.py',
         '            if c.name == "<init>" and c.where[:1] in ("T", "N", "@"):\n                out.add(self.type_of(mid, c.where))',
         '            if c.name == "<init>" and c.where[:1] in ("T", "N", "@") or c.name == "<ref>":\n                out.add(self.type_of(mid, c.where))'),
    ]),
    ('S52', '389', 'check_cases.py', [
        ('flow/flowgraph.py',
         'limit=40.0',
         'limit=400.0'),
    ]),
    ('corrected', '401', 'check_cases.py', [
        ('flow/flowfacts.py',
         '                self.defs.setdefault(x, []).append(Def(self.conds[k], ctrl, n.start_point[0] + 1))\n',
         '                self.defs.setdefault(x, []).append(Def(self.conds[k], ctrl, n.start_point[0] + 1))\n                self.alias(x, head)\n'),
    ]),
    ('corrected', '387', 'check_cases.py', [
        ('flow/flowgraph.py',
         '            for j, r in enumerate(c.roots):\n                if r == p:\n',
         '            for j, r in enumerate(c.roots):\n                if r == p:\n                    self.conditions(mid, c.ctrl, cost, True)\n'),
    ]),
    ('corrected', '403', 'check_cases.py', [
        ('scale/javafacts.py',
         'out |= F_STATIC if re.search(r"\\bstatic\\b", s) else 0',
         'out |= F_STATIC if any(x.type == "static" for x in c.children) else 0'),
    ]),
    ('corrected', '400,405', 'check_cases.py', [
        ('flow/flowgraph.py',
         'if place[0] == "F" and not self.static_initializer(m):',
         'if place[0] == "F":'),
    ]),
    ('corrected', '404', 'check_cases.py', [
        ('flow/flowfacts.py',
         'if x in text(node).split()[-1])',
         'if x == text(node).split()[-1])'),
    ]),
]


def main():
    wanted, failed = set(sys.argv[1:]), 0
    for hole, programs, check, edits in PROBES:
        if wanted and not wanted & set(programs.split(",")):
            continue
        with tempfile.TemporaryDirectory() as tmp:
            packed = subprocess.run(["git", "-C", str(HERE.parents[1]), "archive", COMMIT, "research/flow", "research/scale"], capture_output=True, check=True)
            subprocess.run(["tar", "-x", "-C", tmp], input=packed.stdout, check=True)
            root = Path(tmp) / "research"
            shutil.rmtree(root / "flow" / "cases")
            (root / "flow" / "cases").symlink_to(HERE / "cases")
            for name in ("check_cases.py", "check_prune.py"):
                shutil.copy(HERE / name, root / "flow" / name)
            for file, old, new in edits:
                text = (root / file).read_text()
                assert text.count(old) == 1, (programs, file)
                (root / file).write_text(text.replace(old, new))
            done = subprocess.run([sys.executable, str(root / "flow" / check), *programs.split(",")], capture_output=True, text=True)
        good = "lost 0," in done.stdout or "removed by mistake 0" in done.stdout
        failed += not good
        print(f"{hole:9s} {programs:12s} {'passes with the change' if good else 'STILL FAILS ' + (done.stdout + done.stderr)[-200:]}", flush=True)
    print(f"probes that did not prove the cause: {failed}")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main())
