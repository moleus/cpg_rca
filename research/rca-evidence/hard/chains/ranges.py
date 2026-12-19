"""Reproduce the two Local methods from ../../deep/slice_java.py with span keys only.
See regression.py for the equivalence check against the frozen implementation.
"""

from collections import defaultdict
from copy import copy
from functools import lru_cache

import modules  # noqa: F401

from frozen import Frozen  # isort: skip
from index_java import args, field, name, val, typename  # isort: skip
from slice_java import Local, contains, identifiers, fork, up, abrupt  # isort: skip


def span(node):
    return node.start_byte, node.end_byte


class RangeLocal(Local):
    def trace(self, expressions, limit=8):
        result = {
            "calls": {},
            "parameters": {},
            "defs": set(),
            "leaves": set(),
            "state": set(),
            "variables": set(),
        }
        seen = {}
        queue = [(e, 0) for e in expressions if e]
        while queue:
            exp, depth = queue.pop(0)
            if depth > limit or seen.get(exp.id, 99) <= depth:
                continue
            seen[exp.id] = depth
            for c in self.calls:
                if contains(exp, c):
                    result["calls"].setdefault(span(c), depth)
            for key, ref in identifiers(exp):
                result["variables"].add(key)
                definite = False
                for n, rhs, kill, scope in self.defs.get(key, ()):
                    if not contains(scope, ref):
                        continue
                    endpoint = (
                        rhs.end_byte
                        if n.type == "enhanced_for_statement" and rhs
                        else n.end_byte
                    )
                    if endpoint > ref.start_byte:
                        continue
                    kind = fork(n, ref, self.m)
                    if kind == 0:
                        continue
                    result["defs"].add(n.start_byte)
                    if rhs:
                        queue.append((rhs, depth + 1))
                    if kind == 2 and kill:
                        definite = True
                        break
                if not definite:
                    if key in self.params:
                        result["parameters"].setdefault(self.params[key], depth)
                    else:
                        result["leaves"].add(key)
                # Possible state transition on this receiver; separate from return-value flow.
                for c in self.calls:
                    if c.end_byte > ref.start_byte:
                        break
                    if val(field(c, "object")) == key and fork(c, ref, self.m):
                        result["state"].add(span(c))
        return result

    def evidence(self, site):
        assert contains(self.m, site)
        values = self.trace(args(site))
        guards = []
        early = []
        exceptional = []
        for p in up(site.parent, self.m):
            if p.type in (
                "if_statement",
                "while_statement",
                "do_statement",
                "for_statement",
                "ternary_expression",
                "switch_expression",
            ):
                cond = field(p, "condition")
                if cond and not contains(cond, site):
                    guards.append(cond)
            elif p.type == "catch_clause":
                body = field(p.parent, "body")
                exceptional.extend(c for c in self.calls if contains(body, c))
            elif p.type == "block":
                for prev in p.named_children:
                    if prev.start_byte >= site.start_byte:
                        break
                    if (
                        prev.type == "if_statement"
                        and not contains(prev, site)
                        and (
                            abrupt(field(prev, "consequence"))
                            or abrupt(field(prev, "alternative"))
                        )
                    ):
                        early.append(field(prev, "condition"))
        ctrl = self.trace(guards)
        gate = self.trace(early)
        prev = [c for c in self.calls if c.end_byte <= site.start_byte]
        return {
            "value": values,
            "guard": ctrl,
            "exit": gate,
            "catch": [span(n) for n in exceptional],
            "before": [span(n) for n in prev],
            "all": [span(n) for n in self.calls if not contains(site, n)],
            "predicates": len(guards),
        }


def callkey(node):
    label = (
        typename(val(field(node, "type")))
        if node.type == "object_creation_expression"
        else name(node)
    )
    return node.start_byte, label, len(args(node))


def remap(loc, delta, rows):
    """Match the existing receiver guess to syntax without re-inferring any types."""
    indexed = defaultdict(list)
    for r in rows:
        indexed[r[2] - delta, r[4], r[5]].append(r)
    found = defaultdict(list)
    for node in loc.calls:
        found[callkey(node)].append(node)
    result = {}
    uncertain = 0
    unpaired = 0
    for key, nodes in found.items():
        choices = indexed[key]
        if len(choices) > 1 and len({c[3] for c in choices}) > 1:
            uncertain += 1
        # The original index gathers invocations before class creation nodes.
        ordered = sorted(nodes, key=lambda x: x.type == "object_creation_expression")
        unpaired += abs(len(choices) - len(ordered))
        for node, choice in zip(ordered, choices):
            result[span(node)] = choice
    unpaired += sum(len(v) for key, v in indexed.items() if key not in found)
    return result, uncertain, unpaired


class Ranges(Frozen):
    expanded = False

    def local(self, sha, mid):
        if not self.expanded:
            return super().local(sha, mid)
        return self.by_range(sha, mid)

    @lru_cache(maxsize=384)  # noqa: B019 - cleared once per repository
    def by_range(self, sha, mid):
        old, delta, lookup = super().local(sha, mid)
        if old is None:
            return old, delta, lookup
        loc = copy(old)
        loc.__class__ = RangeLocal
        table, amb, miss = remap(
            loc, delta, [c for c in self.blob(sha)[2] if c[0] == mid]
        )
        self.audit[sha, mid] = (amb, miss, len(table) - len(lookup))
        return loc, delta, table

    def close(self):
        for f in (self.by_range, super().local, self.blob, self.hits):
            f.cache_clear()
        self.con.close()
        self.index.close()
