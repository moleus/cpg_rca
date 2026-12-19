"""Reconstruct the direct syntax at each newly reached target in the broad union."""

import sys
import zlib
from collections import defaultdict

from modules import DEEP, FRESH, HERE, cohort, read, records, write
from ranges import Ranges, field, span

from common import root  # isort: skip


def run():
    wanted = defaultdict(set)
    for row in read(HERE / "delta.csv"):
        if row["action"] == "add" and int(row["target"]):
            wanted[row["issue"]].add((int(row["file"]), int(row["byte"])))
    sites = {
        r["issue"]: r["sites"]
        for d in (DEEP, FRESH)
        for r in records(d, "features")
        if r["issue"] in wanted
    }
    for group in cohort().values():
        used = [c for c in group if c["key"] in wanted]
        if not used:
            continue
        v = Ranges(used[0])
        v.audit = {}
        v.expanded = True
        for c in used:
            k = c["key"]
            paths = [
                s.split("\t", 1)[1]
                for s in zlib.decompress((root(c) / "trees" / c["parent"]).read_bytes())
                .decode()
                .splitlines()
            ]
            v.snapshot(c)
            observed = set()
            printed = set()
            for s in sites[k]:
                f, b = s["anchor"]
                sha = v.files[f]
                source, methods, raw, _ = v.blob(sha)
                mid = next(i for i, d in enumerate(methods) if d[5] == b)
                loc, delta, table = v.local(sha, mid)
                old = {r[2]: r for r in raw if r[0] == mid}
                call = next(n for n in loc.calls if n.start_byte + delta == s["call"])
                evidence = loc.evidence(call)
                for n in loc.calls:
                    key = span(n)
                    if key not in evidence["all"]:
                        continue
                    r = table[key]
                    targets, strong = v.resolve(r)
                    for gf, gm in targets:
                        tk = v.method_key(gf, gm)
                        if tk not in wanted[k]:
                            continue
                        observed.add(tk)
                        ref = (f, b, s["call"], key, tk)
                        if ref in printed:
                            continue
                        printed.add(ref)
                        assert r != old[r[2]]
                        src2, defs, _, _ = v.blob(v.files[gf])
                        d = defs[gm]
                        token = field(n, "name") or n
                        tied = sum(
                            1 for t in table.values() if t[2] == r[2] and t[4:] == r[4:]
                        )
                        yield {
                            "issue": k,
                            "parent": c["parent"],
                            "source": paths[f],
                            "caller": methods[mid][1],
                            "site_line": s["line"],
                            "call_line": source[: token.start_byte + delta].count(b"\n")
                            + 1,
                            "byte": r[2],
                            "stop": key[1] + delta,
                            "previous": old[r[2]][4],
                            "same_signature": tied,
                            "flow": int(
                                any(
                                    key in evidence[tag]["calls"]
                                    for tag in ("value", "guard")
                                )
                            ),
                            "typed": int(strong),
                            "alternatives": len(targets),
                            "target": paths[gf],
                            "owner": d[0],
                            "method": d[1],
                            "target_line": d[3],
                            "body": int(src2[d[6] - 1 : d[6]] == b"}"),
                        }
            assert observed == wanted[k], (k, observed, wanted[k])
        v.close()


if __name__ == "__main__":
    rows = list(run())
    if "--save" in sys.argv:
        write(HERE / "links.csv", rows)
    assert [{k: str(v) for k, v in r.items()} for r in rows] == read(HERE / "links.csv")
    print(len(rows), "links checked")
