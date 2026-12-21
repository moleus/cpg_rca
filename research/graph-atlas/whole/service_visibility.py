"""Secondary checks on the independent RCAEval release. No Apache labels or ranks."""
import csv
import hashlib
import sys
from collections import Counter, defaultdict
from itertools import permutations
from pathlib import Path

from fourteenth_silence import save, table
from fourteenth_tables import sign


def active(row, minimum):
    return (
        row["has_file"] == row["with_trace"] == "1"
        and min(int(row[x]) for x in ("spans_pre", "spans_post")) >= minimum
    )


def profiles(rows, minimum):
    grouped = defaultdict(list)
    for row in rows:
        if active(row, minimum):
            grouped[row["dataset"], row["service"]].append(row)
    result = []
    for (dataset, service), group in sorted(grouped.items()):
        targets = [x for x in group if x["target"] == "1"]
        if not targets:
            continue
        others = [x for x in group if x["target"] == "0"]
        assert not {x["case"] for x in others} & {x["case"] for x in targets}
        r = dict(min_spans_per_side=minimum, dataset=dataset, service=service)
        for label, part in (("elsewhere", others), ("target", targets)):
            r[label] = len(part)
            r[label + "_silent"] = sum(x["total"] == "0" for x in part)
            r[label + "_silent_before"] = sum(x["pre"] == "0" for x in part)
            r[label + "_silent_after"] = sum(x["post"] == "0" for x in part)
        result.append(r)
    return result


def association(rows):
    # Hold the outcome counts together by service, including every repetition.
    # An assignment randomizes which service bears each background silence flag.
    distribution = Counter({0: 1})
    observed = flagged = n = silent = 0
    for ds in sorted({r["dataset"] for r in rows}):
        matched = [r for r in rows if r["dataset"] == ds and r["elsewhere"]]
        flags = [2 * r["elsewhere_silent"] > r["elsewhere"] for r in matched]
        counts = [r["target_silent"] for r in matched]
        observed += sum(x * f for x, f in zip(counts, flags))
        flagged += sum(r["target"] * f for r, f in zip(matched, flags))
        n += sum(r["target"] for r in matched)
        silent += sum(counts)
        assert len(flags) <= 5
        later = Counter()
        for perm in set(permutations(flags)):
            score = sum(x * f for x, f in zip(counts, perm))
            for base, ways in distribution.items():
                later[base + score] += ways
        distribution = later
    tail = sum(v for k, v in distribution.items() if k >= observed)
    total = sum(distribution.values())
    return dict(n=n, silent=silent, flagged=flagged, flagged_silent=observed,
                tail=tail, assignments=total, p_upper=tail / total)


def contrast(rows, feature, changed):
    # Change in the Top-1 gap, not the marginal impact of clipping one ranker.
    block = Counter()
    before = after = gain = loss = 0
    for a, b in rows:
        assert a["case"] == b["case"] and a["scenario"] == b["scenario"]
        x = int(a["scope"] == "1") - int(a[feature] == "1")
        y = int(b["scope"] == "1") - int(b[feature] == "1")
        before += x
        after += y
        block[a["scenario"]] += y - x
        gain += int(y > x)
        loss += int(y < x)
    return dict(dataset=rows[0][0]["dataset"], comparator=feature, mode=changed,
                n=len(rows), scenarios=len(block), full_gap=before, changed_gap=after,
                increased=gain, decreased=loss, interaction=after-before,
                changed_scenarios=sum(x != 0 for x in block.values()), p_two=sign(block))


def main(root, out):
    assert __debug__
    service = table(root, "service")
    assert len(service) == len({(r["case"], r["service"]) for r in service})
    assert all(int(r["pre"]) + int(r["post"]) == int(r["total"]) for r in service)
    targets = [r for r in service if r["target"] == "1"]
    assert len({r["case"] for r in targets}) == len(targets) == 360
    assert sum(active(r, 1) for r in targets) == 225
    matched, tests = [], []
    for m in (1, 10, 100):
        rows = profiles(service, m)
        matched.extend(rows)
        test = association(rows)
        tests.append(dict(min_spans_per_side=m, eligible=sum(r["target"] for r in rows), **test))
    f = root / "rpc_loss.csv"
    assert hashlib.sha256(f.read_bytes()).hexdigest() == (
        "854f73262b5446bc1fdba51d5f5e4d3b5d82b49093ee3cf473f7a9627cb29169"
    )
    with f.open() as stream:
        variants = list(csv.DictReader(stream))
    data = {(r["case"], r["mode"]): r for r in variants}
    assert len(variants) == len(data) == 720
    contrasts, ranks = [], []
    for ds, size in (("RE2-OB", 90), ("RE3-OB", 30)):
        keys = sorted(r["case"] for r in targets if r["dataset"] == ds)
        assert len(keys) == size
        for mode in ("actual", "single", "limit64", "limit128", "limit512", "limit2000"):
            pairs = [(data[k, "actual"], data[k, mode]) for k in keys]
            assert all(x["dataset"] == y["dataset"] == ds for x, y in pairs)
            for other in ("logs", "proto", "all_rpc", "scope"):
                cases = [r for a, r in pairs]
                ranks.append(dict(dataset=ds, mode=mode, method=other, n=len(cases),
                                  hits=sum(r[other] == "1" for r in cases),
                                  differing_from_scope=sum(r[other] != r["scope"] for r in cases),
                                  mrr=round(sum(1/int(r[other]) for r in cases
                                                if int(r[other])) / len(cases), 6)))
                if other == "scope" or mode == "actual":
                    continue
                contrasts.append(contrast(pairs, other, mode))
    out.mkdir(exist_ok=True, parents=True)
    save(out / "rpc-variants.csv", ranks)
    save(out / "visibility.csv", matched)
    save(out / "alignment.csv", tests)
    save(out / "interactions.csv", contrasts)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
