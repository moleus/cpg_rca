"""Measure the joint root cap intervention on frozen scores in two Apache waves."""
import csv
import sys
from collections import Counter
from pathlib import Path

from fourteenth_retention import interval
from fourteenth_silence import save
from fourteenth_tables import sign

SIZES = {"fourteenth": 466, "fifteenth": 91}
FIELDS = ("values_targets", "receiver_targets", "deep_receiver_targets", "supplied", "distance")


def keyed(root, name):
    with (root / (name + ".csv")).open() as f:
        rows = list(csv.DictReader(f))
    index = {x["issue"]: x for x in rows}
    assert len(rows) == len(index)
    return index


def classify(a, b):
    return "both" if a and b else "log" if a else "stack" if b else "neither"


def read(wave):
    root = Path(__file__).parent / "results" / wave
    obs = keyed(root, "observations")
    before = keyed(root, "prior-audit")
    after = keyed(root, "all-audit")
    assert len(obs) == SIZES[wave] and obs.keys() == before.keys() == after.keys()
    for key, r in sorted(obs.items()):
        a, b = before[key], after[key]
        for k in ("repo", "manifest", "version", "digest", "pool", "initialized",
                  "primary", "parsed", "gold", "mapped", "declarations"):
            assert a[k] == b[k], (key, k)
        assert a["built"] == b["built"] == "1"
        assert a["repo"] == r["repo"]
        delta = [int(b[k]) - int(a[k]) for k in ("anchors", "stack")]
        assert delta == [int(r[k]) for k in ("limited_anchors", "limited_stack")]
        assert all(int(b[k]) == int(r[k]) for k in ("anchors", "stack"))
        row = dict(wave=wave, issue=key, repo=r["repo"], primary=int(a["primary"]),
                   extra_log=delta[0], extra_stack=delta[1], cap=classify(*delta),
                   baseline=classify(int(r["anchors"]), int(r["stack"])),
                   first=classify(int(r["first"]), int(r["frames1"])),
                   short=classify(int(r["limit128"]), int(r["frames5"])))
        for k in FIELDS:
            row[k + "_before"] = int(a[k])
            row[k + "_after"] = int(b[k])
            if not any(delta):
                assert a[k] == b[k], (key, k)
        yield row


def endpoint(field, value):
    return int(value > 0) if field.endswith("_targets") else int(1 <= value <= 10)


def compare(tag, name, rows, field):
    effects = Counter()
    pairs = Counter()
    changed = 0
    for r in rows:
        a, b = (r[field + s] for s in ("_before", "_after"))
        changed += int(a != b)
        i, j = endpoint(field, a), endpoint(field, b)
        effects[r["repo"]] += j - i
        pairs[i, j] += 1
    sizes = Counter(r["repo"] for r in rows)
    lo, hi = interval(effects, sizes)
    return dict(wave=tag, subset=name, metric=field, n=len(rows), projects=len(sizes),
                restored_log=sum(r["extra_log"] for r in rows),
                restored_stack=sum(r["extra_stack"] for r in rows), raw_changed=changed,
                before=pairs[1, 0]+pairs[1, 1], after=pairs[0, 1]+pairs[1, 1],
                gain=pairs[0, 1], loss=pairs[1, 0],
                delta_pp=round(100*sum(effects.values())/len(rows), 3),
                lo_pp=lo, hi_pp=hi, p_project=sign(effects))


def main(out):
    assert __debug__
    cases = [r for wave in SIZES for r in read(wave)]
    assert len({r["issue"] for r in cases}) == sum(SIZES.values())
    comparisons, availability, paired = [], [], []
    for wave in (*SIZES, "pooled"):
        data = [r for r in cases if r["wave"] == wave or wave == "pooled"]
        subsets = {"intake": data, "primary": [r for r in data if r["primary"]],
                   "changed": [r for r in data if r["cap"] != "neither"]}
        for name in ("log", "stack", "both", "neither"):
            subsets[name] = [r for r in data if r["cap"] == name]
        for name, rows in subsets.items():
            if rows:
                comparisons.extend(compare(wave, name, rows, k) for k in FIELDS)
        for variant in ("baseline", "first", "short"):
            counts = Counter(r[variant] for r in data)
            availability.append(dict(wave=wave, variant=variant, n=len(data),
                                     **{k: counts[k] for k in ("log", "stack", "both", "neither")}))
            if variant != "baseline":
                for group in ("intake", "primary"):
                    rows = subsets[group]
                    changes = Counter()
                    gains = losses = 0
                    for r in rows:
                        diff = int(r[variant] != "neither") - int(r["baseline"] != "neither")
                        changes[r["repo"]] += diff
                        gains += int(diff > 0)
                        losses += int(diff < 0)
                    sizes = Counter(r["repo"] for r in rows)
                    lo, hi = interval(changes, sizes)
                    paired.append(dict(wave=wave, variant=variant, subset=group, n=len(rows),
                                       projects=len(sizes), gain=gains, loss=losses,
                                       delta_pp=round(100*(gains-losses)/len(rows), 3),
                                       lo_pp=lo, hi_pp=hi, p_project=sign(changes)))
    out.mkdir(exist_ok=True, parents=True)
    save(out / "availability-change.csv", paired)
    save(out / "cases.csv", cases)
    save(out / "comparisons.csv", comparisons)
    save(out / "availability.csv", availability)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
