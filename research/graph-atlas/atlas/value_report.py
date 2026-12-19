import csv, gzip, json, zipfile
from collections import Counter
from .report import by_key, hit, save, exact

models = "state model exact votes field symbol signal joint soft selective".split()
controls = ["mixed", "producers", *models[:-1]]


def audit():
    with open("fifth-reviews.csv") as f:
        rows = list(csv.DictReader(f))
    labels = {r["issue"]: r["hypothesis"] for r in rows}
    pairs = by_key("fifth-pairs")
    ranking = by_key("values-test")
    assert len(labels) == len(rows)
    assert set(labels) == {k for k, r in ranking.items() if int(r["strict"])}
    assert ranking.keys() == pairs.keys()
    detail = []
    populations = []
    for w in ("content", "infra", "related"):
        transfer = by_key("transfer-" + w)
        sub = by_key("substance-" + w)
        bounds = by_key("boundaries-" + w)
        with (
            zipfile.ZipFile("remote-" + w + ".zip") as base,
            zipfile.ZipFile("gaps-fifth.zip") as features,
            zipfile.ZipFile("producer-" + w + ".zip") as producer,
            zipfile.ZipFile("valueflow-test.zip") as values,
        ):
            for k, r in by_key("stages-" + w).items():
                a = ranking[k]
                t = transfer[k]
                assert a["scope"] == r["scope"] == t["scope"]
                assert a["strict"] == r["strict"] == t["strict"]
                assert a["previous"] == t["retrieved"]
                populations.append(
                    dict(
                        issue=k,
                        repo=r["repo"],
                        scope=r["scope"],
                        clean=int(a["clean"]),
                        strict=int(a["strict"]),
                        **{
                            m: int(bounds[k][m])
                            for m in "javac_errors hunks outside javac indexed both agree".split()
                        },
                    )
                )
                if not int(r["strict"]):
                    continue
                prefix = r["repo"] + "/" + k + ".gz"
                gold = set(
                    json.loads(gzip.decompress(base.read("remote/" + prefix)))["gold"]
                )
                feats = json.loads(gzip.decompress(features.read("gaps/" + prefix)))[
                    "values"
                ]
                assert int(a["gold"]) == len(gold) > 0
                extra = json.loads(gzip.decompress(values.read("valueflow/" + prefix)))
                rem = json.loads(gzip.decompress(base.read("remote/" + prefix)))[
                    "features"
                ]
                prod = json.loads(gzip.decompress(producer.read("producer/" + prefix)))[
                    "values"
                ]
                masked = {j for j, v in rem.items() if v[3] or v[4]} | {
                    j for j, v in prod.items() if v[0]
                }
                pool = (set(feats) - masked) | set(extra["added"])
                assert not pool.intersection(masked)
                assert len(set(feats) - masked) == int(a["original_size"]), (
                    k,
                    len(feats),
                    len(masked),
                    a["original_size"],
                )
                assert len(gold.intersection(feats)) == int(a["previous"])
                assert len(gold & pool) == int(a["retrieved"])
                assert len(pool) == int(a["pool"])
                chosen = set(json.loads(a["selective_top"]))
                actual = gold - set(json.loads(sub[k]["unchanged_keys"]))
                assert hit(a, "selective") <= bool(gold & chosen)
                detail.append(
                    dict(
                        issue=k,
                        repo=r["repo"],
                        hypothesis=labels[k],
                        clean=int(a["clean"]),
                        outside=int(r["outside"]),
                        prior=int(r["prior"]),
                        slice_pool=int(r["retrieved"]),
                        before=int(bool(gold.intersection(feats))),
                        retrieved=int(bool(gold & pool)),
                        complete=int(gold <= pool),
                        missing=int(not (gold & pool)),
                        rank_miss=int(bool(gold & pool) and not hit(a, "selective")),
                        no_change=int(not actual),
                        sliced=int(r["sliced"]),
                        witness=int(a["witness"]),
                        **{
                            m: int(bool(int(a[m])))
                            for m in "typed typed_gold written written_gold literal literal_gold distinctive distinctive_gold caller_gold callee_gold owner_gold".split()
                        },
                        unique=int(int(a["distinctive"]) == 1),
                        **{m: int(r[m]) for m in ("distant", "producers", "hidden")},
                        mixed=int(hit(t, "mixed")),
                        **{m: int(hit(a, m)) for m in models},
                        substantive=int(hit(a, "selective") and bool(actual & chosen)),
                        rank=int(a["selective"]),
                    )
                )
    assert len(populations) == len(pairs) == len({r["issue"] for r in populations})
    save("values-audit", detail)
    summary = []
    paired = []
    census = []
    for pop in ("raw", "new_raw", "related", "clean"):

        def include(r):
            return {
                "raw": True,
                "new_raw": r["repo"] != "jackrabbit",
                "related": r["repo"] == "jackrabbit",
                "clean": r["clean"],
            }[pop]

        allrows = [r for r in populations if include(r)]
        census.append(
            dict(
                group=pop,
                n=len(allrows),
                **{
                    m: sum(r["scope"] == m for r in allrows)
                    for m in "unmapped unresolved logger same_file adjacent remote".split()
                },
                **{
                    m: sum(r[m] for r in allrows)
                    for m in "strict javac_errors hunks outside javac indexed both agree".split()
                },
            )
        )
        data = [r for r in detail if include(r)]
        for c in controls:
            count = Counter((r["selective"], r[c]) for r in data)
            a, b = count[1, 0], count[0, 1]
            paired.append(
                dict(
                    population=pop,
                    control=c,
                    wins=a,
                    losses=b,
                    both=count[1, 1],
                    neither=count[0, 0],
                    p_exact=round(exact(a, b), 7),
                )
            )
        groups = {
            "all": data,
            "outside": [r for r in data if r["outside"]],
            "unique": [r for r in data if r["unique"]],
        }
        for k in ("repo", "hypothesis"):
            for name in sorted({r[k] for r in (allrows if k == "repo" else data)}):
                groups[name] = [r for r in data if r[k] == name]
        for name, group in groups.items():
            summary.append(
                dict(
                    population=pop,
                    group=name,
                    n=len(group),
                    **{
                        m: sum(r[m] for r in group)
                        for m in detail[0]
                        if m not in ("issue", "repo", "hypothesis", "clean", "rank")
                    },
                )
            )
    save("values-summary", summary)
    save("values-population", census)
    save("values-contrasts", paired)


if __name__ == "__main__":
    audit()
