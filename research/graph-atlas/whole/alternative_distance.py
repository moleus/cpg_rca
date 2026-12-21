"""Exploratory ablation after seeing the losses. No fitted parameters or new roots."""

import lzma
from collections import Counter, defaultdict
from itertools import groupby

from alternative_competition import save
from alternative_verify import BASE, ROOT, WAVES, read, signals
from fourteenth_tables import sign

controls = ("checked", "walk24", "walk")
additional = (
    "checked_deep",
    "distance24",
    "distance_deep",
    "ordinary24",
    "ordinary_deep",
)
models = controls + additional


def replay(batch, features):
    # The same eligible methods as the planned models. Distance variants
    # only replace the stored/supplied tiers with the existing receiver bonus.
    values = {}
    for r in batch:
        i = r["id"]
        base = float(r["prior_score"] or 0)
        scores = dict.fromkeys(models, base)
        values[i] = scores
        if r["production"] == "0" or r["all_role"] != "0":
            continue
        arcs = features.get(i, {})
        for name in models:
            if name in ("ordinary24", "ordinary_deep"):
                column = "all_receiver" if name == "ordinary24" else "all_deep_receiver"
                e = int(r[column])
                if e > 0:
                    scores[name] += 0.32 / (3 + e)
                continue
            j = 0 if name in ("checked", "checked_deep") else 2
            d, bits = arcs.get(j, (-1, 0))
            e, f = arcs.get(j + 1, (-1, 0))
            capped = name in ("checked", "walk24", "distance24")
            if bits & 4 or (capped and d > 24) or name.startswith("distance"):
                bits = 0
            if f & 4 or (capped and e > 24):
                e = -1
            if bits & 2:
                scores[name] += 0.25
            elif bits & 1:
                scores[name] += 0.10
            elif e > 0:
                scores[name] += 0.32 / (3 + e)
    return values


def main():
    stream = iter(signals())
    cursor = next(stream, None)
    labels = defaultdict(set)
    for r in read(ROOT / "top-and-edits.tsv.gz"):
        if r["edit"] == "1":
            labels[r["issue"]].add(r["id"])
    cases = {r["issue"]: r for r in read(ROOT / "cases.csv")}
    details = []
    out = []
    for w in WAVES:
        with lzma.open(BASE / w / "methods.tsv.xz", "rb") as f:
            names = f.readline().decode().strip().split("\t")
            for k, lines in groupby(f, lambda b: b.split(b"\t", 1)[0].decode()):
                if k not in cases:
                    continue
                batch = [
                    dict(zip(names, x.decode().rstrip("\n").split("\t"), strict=True))
                    for x in lines
                ]
                data = {}
                if cursor is not None and cursor[0] == k:
                    data = cursor[1]
                    cursor = next(stream, None)
                values = replay(batch, data)
                ref = cases[k]
                assert len(values) == int(ref["pool"])
                row = {key: ref[key] for key in ("issue", "repo", "wave", "pool")}
                row["initialized"] = int(ref["initialized"])
                for model in models:
                    scores = sorted(s[model] for s in values.values())
                    best = max(values[i][model] for i in labels[k])
                    rank = sum(x >= best for x in scores)
                    if model in controls:
                        assert int(ref[model]) == rank
                    row[model] = rank
                    if model in additional:
                        row[model + "_best"] = best
                        row[model + "_tenth"] = scores[-10]
                        row[model + "_tie_end"] = sum(x >= scores[-10] for x in scores)
                details.append(row)
        print("verified distance controls", w, len(details), flush=True)
    assert len(details) == len(cases) == 232 and cursor is None
    for group, waves in (
        ("historical", WAVES[:-1]),
        ("fourteenth", WAVES[-1:]),
        ("combined", WAVES),
    ):
        part = [r for r in details if r["wave"] in waves]
        for old, new in (
            ("checked", "checked_deep"),
            ("checked_deep", "walk"),
            ("walk24", "distance24"),
            ("walk", "distance_deep"),
            ("initialized", "distance24"),
            ("initialized", "distance_deep"),
            ("ordinary24", "distance24"),
            ("ordinary_deep", "distance_deep"),
            ("initialized", "ordinary24"),
            ("initialized", "ordinary_deep"),
        ):
            blocks = Counter()
            gain = loss = 0
            for r in part:
                delta = int(r[new] <= 10) - int(r[old] <= 10)
                gain += delta == 1
                loss += delta == -1
                blocks[r["repo"]] += delta
            out.append(
                {
                    "group": group,
                    "reports": len(part),
                    "old": old,
                    "new": new,
                    "old_hits": sum(r[old] <= 10 for r in part),
                    "new_hits": sum(r[new] <= 10 for r in part),
                    "gain": gain,
                    "loss": loss,
                    "p_project": sign(blocks),
                    "top1": sum(r[new] == 1 for r in part),
                    "mrr30": sum(1 / r[new] for r in part if r[new] <= 30) / len(part),
                }
            )
    save("distance-cases.csv", details)
    save("distance-groups.csv", out)


if __name__ == "__main__":
    main()
