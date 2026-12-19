"""Generate ranked hypotheses exclusively from parent blobs and runtime-like log fragments."""

import json
import sqlite3
import sys
import zlib
from array import array
from collections import Counter, defaultdict
from functools import lru_cache

from index_java import PARSER, args, db, decode
from inputs import TMP, cases, tree
from slice_java import METHODS, Local, at
from views import WEIGHT, parse


class Resolver:
    def __init__(self, repo):
        self.repo = repo
        self.con = db(repo)
        self.index = sqlite3.connect(TMP / (repo + ".symbols"))
        self.bid = {sha: i for i, sha in self.index.execute("select i,sha from id")}

    @lru_cache(maxsize=384)
    def blob(self, sha):
        data = self.con.execute(
            "select source,defs,calls,sites from blobs where sha=?", (sha,)
        ).fetchone()
        return (
            zlib.decompress(data[0]),
            decode(data[1]),
            decode(data[2]),
            decode(data[3]),
        )

    @lru_cache(maxsize=384)
    def local(self, sha, mid):
        src, methods, calls, _ = self.blob(sha)
        _, _, _, _, _, start, stop = methods[mid]
        prefix = b"class Host { "
        tree = PARSER.parse(prefix + src[start:stop] + b" }").root_node
        m = at(tree, len(prefix), METHODS)
        if not m or tree.has_error:
            tree = PARSER.parse(src).root_node
            m = at(tree, start, METHODS)
            if not m:
                return None, 0, {}
            delta = 0
        else:
            delta = start - len(prefix)
        return Local(m), delta, {c[2] - delta: c for c in calls if c[0] == mid}

    @lru_cache(maxsize=8192)
    def hits(self, kind, owner, method, arity):
        if owner:
            rows = self.index.execute(
                "select hits from lists where kind=? and owner=? and method=? and arity=?",
                (kind, owner, method, arity),
            )
        else:
            rows = self.index.execute(
                "select hits from lists where kind=? and method=? and arity=?",
                (kind, method, arity),
            )
        vals = array("I")
        for (packed,) in rows:
            vals.frombytes(zlib.decompress(packed))
        return vals

    def select(self, files):
        self.files = list(files.values())
        self.paths = list(files.keys())
        self.by_id = defaultdict(list)
        for i, b in enumerate(self.files):
            self.by_id[self.bid[b]].append(i)
        self.memo = {}

    def targets(self, kind, owner, method, arity):
        key = (kind, owner, method, arity)
        if key in self.memo:
            return self.memo[key]
        step = 3 if kind == "C" else 2
        cap = 12 if kind == "C" else 4
        if not owner:
            cap = min(cap, 2)
        vals = self.hits(*key)
        result = []
        for i in range(0, len(vals), step):
            if vals[i] in self.by_id:
                result.extend((p, *vals[i + 1 : i + step]) for p in self.by_id[vals[i]])
                if len(result) > cap:
                    result = []
                    break
        self.memo[key] = result
        return result

    def resolve(self, call):
        _, _, _, owner, method, n = call
        if method in (
            "info",
            "warn",
            "trace",
            "error",
            "debug",
            "fatal",
            "println",
            "log",
        ):
            return [], False
        if owner:
            matches = self.targets("D", owner, method, n)
            if matches:
                return matches, True
        if len(method) < 4 or method in (
            "equals",
            "toString",
            "hashCode",
            "close",
            "size",
            "valueOf",
            "parse",
            "read",
            "write",
            "format",
            "length",
            "isEmpty",
        ):
            return [], False
        return self.targets("D", "", method, n), False

    def method_key(self, f, mid):
        meta = self.blob(self.files[f])[1][mid]
        return (f, meta[5])

    def resolve_points(self, out, group, values, lookup, exclude, weight=1):
        for point, factor in values.items():
            if point not in lookup:
                continue
            targets, strong = self.resolve(lookup[point])
            for f, m in targets:
                if (f, m) == exclude:
                    continue
                k = self.method_key(f, m)
                score = weight * factor * (1 if strong else 0.25) / len(targets)
                out[group][k] = max(out[group][k], score)
                if strong:
                    out["typed_" + group][k] = max(out["typed_" + group][k], score)

    def routes(self, f, mid, point):
        out = defaultdict(Counter)
        sha = self.files[f]
        loc, delta, lookup = self.local(sha, mid)
        facts = Counter()
        if loc is None:
            return out, {"missing": 1}
        site = next((x for x in loc.calls if x.start_byte == point - delta), None)
        if site is None:
            return out, {"missing": 1}
        evidence = loc.evidence(site)
        facts["guards"] = evidence["predicates"]
        facts["catch"] = len(evidence["catch"])
        facts["earlier"] = len(evidence["before"])
        facts["all"] = len(evidence["all"])
        flow = {}
        params = set()
        state = set()
        for tag in ("value", "guard", "exit"):
            info = evidence[tag]
            facts[tag + "_calls"] = len(info["calls"])
            facts[tag + "_defs"] = len(info["defs"])
            facts[tag + "_params"] = len(info["parameters"])
            facts[tag + "_unresolved"] = len(info["leaves"])
            weights = {p: 1 / (1 + v) for p, v in info["calls"].items()}
            self.resolve_points(out, tag, weights, lookup, (f, mid))
            if tag != "exit":
                params.update(info["parameters"])
                state.update(info["state"])
                for p, w in weights.items():
                    flow[p] = max(flow.get(p, 0), w)
        self.resolve_points(out, "flow", flow, lookup, (f, mid))
        self.resolve_points(out, "state", {p: 1 for p in state}, lookup, (f, mid))
        for tag in ("all", "catch", "before"):
            pts = evidence[tag]
            if tag == "before":
                pts = list(reversed(pts))
                self.resolve_points(
                    out,
                    "nearest",
                    {p: 1 / (i + 1) for i, p in enumerate(pts)},
                    lookup,
                    (f, mid),
                )
                self.resolve_points(
                    out, "adjacent", {p: 1 for p in pts[:1]}, lookup, (f, mid)
                )
            else:
                self.resolve_points(out, tag, {p: 1 for p in pts}, lookup, (f, mid))
        # One further hop via an actual returned expression. Control: all calls in that same callee.
        for point0, w in sorted(flow.items(), key=lambda entry: -entry[1])[:8]:
            if point0 not in lookup:
                continue
            targets, strong = self.resolve(lookup[point0])
            if not strong:
                continue
            for gf, gm in targets:
                if (gf, gm) == (f, mid):
                    continue
                other, d2, table = self.local(self.files[gf], gm)
                if not other:
                    continue
                ret = other.trace(other.returns)
                self.resolve_points(
                    out,
                    "returned",
                    {p: 1 / (d + 1) for p, d in ret["calls"].items()},
                    table,
                    (gf, gm),
                    w / len(targets),
                )
                self.resolve_points(
                    out,
                    "callee_all",
                    {p: 1 for p in table},
                    table,
                    (gf, gm),
                    w / len(targets),
                )
        # Follow formal parameters to the actual arguments at typed incoming calls.
        owner, method, n, *_ = self.blob(sha)[1][mid]
        incoming = self.targets("C", owner, method, n) if owner else []
        facts["callers"] = len(incoming)
        for cf, cm, byte in incoming:
            if (cf, cm) == (f, mid):
                continue
            caller = self.method_key(cf, cm)
            out["caller"][caller] = 1 / len(incoming)
            if not params:
                continue
            out["param_caller"][caller] = 1 / len(incoming)
            other, d2, table = self.local(self.files[cf], cm)
            if not other:
                continue
            actual = next((x for x in other.calls if x.start_byte == byte - d2), None)
            if not actual:
                continue
            arglist = args(actual)
            for tag, idx in [
                ("argument", params),
                ("other_argument", set(range(len(arglist))) - params),
            ]:
                details = other.trace(
                    [arglist[i] for i in sorted(idx) if i < len(arglist)]
                )
                self.resolve_points(
                    out,
                    tag,
                    {p: 1 / (v + 1) for p, v in details["calls"].items()},
                    table,
                    (cf, cm),
                    1 / len(incoming),
                )
        facts["flow"] = len(flow)
        facts["flow_targets"] = len(out["flow"])
        facts["typed_flow_targets"] = len(out["typed_flow"])
        facts["contrary"] = int(
            bool(flow)
            and bool(evidence["before"])
            and evidence["before"][-1] not in flow
        )
        return out, dict(facts)


def route_case(resolver, case, observations, strings, neutral=False):
    files = tree(case)
    indexes = {p: i for i, p in enumerate(files)}
    resolver.select(files)
    result = []
    cached = {}
    for i, options in enumerate(observations):
        if not options:
            continue
        event = None if neutral else parse(strings[i])
        equal = [m for m in options if m[0] == options[0][0]]

        def preference(m):
            if neutral:
                return 0
            return 2 * int(m[1].split("/")[-1][:-5] == event.cls) + int(
                m[5].upper() == event.level
            )

        best = max(map(preference, equal))
        chosen = [m for m in equal if preference(m) == best]
        if len(chosen) > 6:
            continue
        for score, path, mid, line, offset, level, sig in chosen:
            f = indexes[path]
            anchor = resolver.method_key(f, mid)
            if (f, mid, offset) not in cached:
                cached[f, mid, offset] = resolver.routes(f, mid, offset)
            routes, facts = cached[f, mid, offset]
            record = {
                k: [[a, b, round(v, 8)] for (a, b), v in counter.items()]
                for k, counter in routes.items()
                if counter
            }
            weight = (
                1 / len(chosen)
                if neutral
                else (
                    (1 + int(WEIGHT[event.level] >= 4))
                    * (1 + int(best >= 2))
                    / len(chosen)
                )
            )
            result.append(
                dict(
                    event=i,
                    anchor=anchor,
                    call=offset,
                    line=line,
                    sig=sig,
                    weight=weight,
                    facts=facts,
                    routes=record,
                )
            )
    return result


def run(repo):
    resolver = Resolver(repo)
    logs = json.loads((TMP / "logs.json").read_text())
    matches = json.loads((TMP / (repo + ".matches")).read_text())
    saved = TMP / "routes"
    saved.mkdir(exist_ok=True)
    for i, c in enumerate(cases(repo)):
        key = c["key"]
        dest = saved / (key + ".json")
        if not dest.exists():
            records = route_case(resolver, c, matches[key], logs[key])
            dest.write_text(json.dumps(records, separators=(",", ":")))
        if i % 50 == 0:
            print(repo, i, flush=True)


if __name__ == "__main__":
    for repo in sys.argv[1:]:
        run(repo)
