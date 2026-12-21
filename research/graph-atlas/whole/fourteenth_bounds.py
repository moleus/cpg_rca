"""Post-evaluation diagnostics only. These label-dependent bounds are not rankings."""

import csv
import lzma
from collections import defaultdict
from itertools import groupby

from fourteenth_tables import BASE, hit, indexed, save, table


def main():
    outcomes = {
        r["issue"]: r
        for r in table(BASE / "site-cases.csv")
        if r["view"] == "all" and r["primary"] == "1"
    }
    assert len(outcomes) == 79
    edits = defaultdict(dict)
    with lzma.open(BASE / "decisions.tsv.xz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["issue"] in outcomes and r["edit"] == "1" and r["view"] == "all":
                edits[r["issue"]][r["id"]] = r
    audits = indexed(BASE / "all-audit.csv")
    decomposition = []
    with lzma.open(BASE / "methods.tsv.xz", "rt") as f:
        rows = csv.reader(f, delimiter="\t")
        names = next(rows)
        fields = ("values", "receiver", "deep_values", "deep_receiver")
        ii = [names.index("all_" + k) for k in fields]
        for key, pool in groupby(rows, lambda r: r[0]):
            if key not in outcomes:
                continue
            ref = outcomes[key]
            targets = edits[key]
            assert len(targets) == int(ref["mapped"]) == int(ref["gold"]) > 0
            values = []
            reached = set()
            found = set()
            for r in pool:
                if r[1] not in targets:
                    values.append(float(r[4] or 0))
                    continue
                found.add(r[1])
                assert float(targets[r[1]]["initialized"]) == float(r[4] or 0)
                for k, i in zip(fields, ii, strict=True):
                    if int(r[i]) > 0:
                        reached.add(k)
            assert found == targets.keys() and len(values) + len(targets) == int(
                ref["pool"]
            )
            assert reached == {k for k in fields if int(audits[key][k + "_targets"])}
            base = hit(ref["initialized"])
            short = int(bool(reached.intersection(fields[:2])))
            deep = int(bool(reached.intersection(fields[2:])))
            assert short <= deep
            result = {
                "issue": key,
                "repo": ref["repo"],
                "initialized_hit": base,
                "reachable_24": short,
                "reachable_unbounded": deep,
                "ceiling_24": int(base or short),
                "ceiling_unbounded": int(base or deep),
            }
            for name in ("checked", "unchecked"):
                actual = hit(ref[name])
                positive = any(r[name + "_kind"] != "none" for r in targets.values())
                assert actual <= int(base or positive) <= int(base or short)
                # With label knowledge, turn off every increment on a non-edit.
                # Positive increments on all edits stay fixed. Preserve worst ties.
                scores = [float(r[name + "_score"]) for r in targets.values()]
                best = max(scores)
                fantasy = scores.count(best) + sum(x >= best for x in values)
                assert fantasy <= int(ref[name])
                assert hit(fantasy) <= int(base or positive)
                result.update(
                    {
                        name + "_hit": actual,
                        name + "_bonus": int(positive),
                        name + "_bonus_ceiling": int(base or positive),
                        name + "_oracle_rank": fantasy,
                        name + "_oracle_hit": hit(fantasy),
                    }
                )
            decomposition.append(result)
    assert len(decomposition) == 79
    for k in list(decomposition[0])[2:]:
        if not k.endswith("rank"):
            print(k, sum(r[k] for r in decomposition))
    save("primary-bounds", decomposition)


if __name__ == "__main__":
    assert __debug__
    main()
