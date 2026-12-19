"""Identical retrieval inputs. Save only numerical changes to methods and votes."""

import gzip
import json
import time

from modules import DEEP, FRESH, HERE, cohort, records, write
from ranges import Ranges


def canonical(out):
    return {
        tag: sorted([f, b, round(v, 8)] for (f, b), v in vals.items())
        for tag, vals in out.items()
        if vals
    }


def changes(case, sites, v):
    if not sites:
        return [case["key"], [], 0, 0, 0]
    v.snapshot(case)
    replacements = []
    seen = set()
    original = 0
    extra = 0
    for i, site in enumerate(sites):
        f, b = site["anchor"]
        point = site["call"]
        if (f, b, point) in seen:
            continue
        seen.add((f, b, point))
        sha = v.files[f]
        mid = next(j for j, d in enumerate(v.blob(sha)[1]) if d[5] == b)
        v.expanded = False
        old, oldfacts = v.routes(f, mid, point)
        prior = canonical(old)
        assert prior == {t: sorted(vals) for t, vals in site["routes"].items()}, (
            case["key"],
            i,
        )
        assert site["facts"] == oldfacts
        v.expanded = True
        new, newfacts = v.routes(f, mid, point)
        revised = canonical(new)
        original += oldfacts.get("flow", 0)
        extra += newfacts.get("flow", 0) - oldfacts.get("flow", 0)
        if prior != revised:
            replacements.append(
                [
                    i,
                    {
                        k: revised.get(k, [])
                        for k in sorted(prior.keys() | revised.keys())
                        if prior.get(k) != revised.get(k)
                    },
                ]
            )
    assert extra >= 0
    return [case["key"], replacements, len(seen), original, extra]


def main():
    lookup = {
        r["issue"]: r["sites"] for d in (DEEP, FRESH) for r in records(d, "features")
    }
    audited = []
    with gzip.GzipFile(
        filename=str(HERE / "changes.jsonl.gz"), mode="wb", mtime=0
    ) as stream:
        for repo, group in cohort().items():
            start = time.monotonic()
            v = Ranges(group[0])
            v.audit = {}
            for c in group:
                row = changes(c, lookup[c["key"]], v)
                stream.write((json.dumps(row, separators=(",", ":")) + "\n").encode())
            print(
                repo,
                len(v.audit),
                [sum(x) for x in zip(*v.audit.values())],
                round(time.monotonic() - start, 1),
                flush=True,
            )
            audited.append(
                {
                    "repo": repo,
                    "methods": len(v.audit),
                    "ambiguous": sum(x[0] for x in v.audit.values()),
                    "unpaired": sum(x[1] for x in v.audit.values()),
                    "extra": sum(x[2] for x in v.audit.values()),
                }
            )
            v.close()
    write(HERE / "audit.csv", audited)


if __name__ == "__main__":
    main()
