import csv, gzip, json, zipfile
from collections import Counter
from .report import by_key, hit, save, exact

models = "selective soft only boundary wide stream retained light".split()
controls = ["mixed", "producers", *models[:-1]]


def audit():
    with open("sixth-reviews.csv") as f:
        rows = list(csv.DictReader(f))
    labels = {r["issue"]: r["hypothesis"] for r in rows}
    pairs = by_key("sixth-pairs")
    ranking = by_key("carriers-test")
    assert len(labels) == len(rows)
    assert set(labels) == {k for k, r in ranking.items() if int(r["strict"])}
    assert ranking.keys() == pairs.keys()
    detail = []
    populations = []
    for w in ("libraries", "containers"):
        transfer = by_key("transfer-" + w)
        sub = by_key("substance-" + w)
        bounds = by_key("boundaries-" + w)
        with (
            zipfile.ZipFile("remote-" + w + ".zip") as base,
            zipfile.ZipFile("gaps-sixth.zip") as features,
            zipfile.ZipFile("producer-" + w + ".zip") as producer,
            zipfile.ZipFile("valueflow-sixth.zip") as values,
            zipfile.ZipFile("carriers-test.zip") as links,
        ):
            for k, r in by_key("stages-" + w).items():
                a = ranking[k]
                t = transfer[k]
                assert a["scope"] == r["scope"] == t["scope"]
                assert a["strict"] == r["strict"] == t["strict"]

                populations.append(
                    dict(
                        issue=k,
                        repo=r["repo"],
                        scope=r["scope"],
                        clean=int(a["clean"]),
                        strict=int(a["strict"]),
                        strict6=int(a["strict6"]),
                        **{
                            m: int(bounds[k][m])
                            for m in "javac_errors hunks outside javac indexed both agree".split()
                        },
                    )
                )
                if not int(a["strict6"]):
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
                assert len(gold.intersection(feats)) == int(t["retrieved"])
                assert len(gold & pool) == int(a["before"])
                graph = json.loads(gzip.decompress(links.read("carriers/" + prefix)))
                assert not gold.intersection(graph["frames"])
                pool = (pool - set(graph["frames"])) | set(graph["added"])
                assert not (masked | set(graph["frames"])) & pool
                assert len(gold & pool) == int(a["retrieved"])
                assert len(pool) == int(a["pool"])
                chosen = set(json.loads(a["light_top"]))
                actual = gold - set(json.loads(sub[k]["unchanged_keys"]))
                assert hit(a, "light") <= bool(gold & chosen)
                detail.append(
                    dict(
                        issue=k,
                        repo=r["repo"],
                        hypothesis=labels[k],
                        clean=int(a["clean"]),
                        outside=int(a["outside"]),
                        targets=len(gold),
                        prior=int(r["prior"]),
                        slice_pool=int(r["retrieved"]),
                        handoff=int(bool(gold.intersection(feats))),
                        before=int(bool(int(a["before"]))),
                        retrieved=int(bool(gold & pool)),
                        complete=int(gold <= pool),
                        missing=int(not (gold & pool)),
                        rank_miss=int(bool(gold & pool) and not hit(a, "light")),
                        no_change=int(not actual),
                        sliced=int(r["sliced"]),
                        witness=int(a["witness"]),
                        **{
                            m: int(bool(int(a[m])))
                            for m in "any_path any_path_gold nested nested_gold shared shared_gold retain retain_gold alias alias_gold mutation mutation_gold stream_write stream_write_gold boundary_write boundary_write_gold persist".split()
                        },
                        **{m: int(r[m]) for m in ("distant", "producers", "hidden")},
                        mixed=int(hit(t, "mixed")),
                        **{m: int(hit(a, m)) for m in models},
                        substantive=int(hit(a, "light") and bool(actual & chosen)),
                        rank=int(a["light"]),
                    )
                )
    assert len(populations) == len(pairs) == len({r["issue"] for r in populations})
    save("carriers-audit", detail)
    summary = []
    paired = []
    census = []
    for pop in ("raw", "clean"):

        def include(r):
            return pop == "raw" or r["clean"]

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
                    for m in "strict strict6 javac_errors hunks outside javac indexed both agree".split()
                },
            )
        )
        data = [r for r in detail if include(r)]
        for c in controls:
            count = Counter((r["light"], r[c]) for r in data)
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
            "path": [r for r in data if r["any_path"]],
            "single": [r for r in data if r["targets"] == 1],
            "outside_single": [r for r in data if r["targets"] == 1 and r["outside"]],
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
                        if m
                        not in (
                            "issue",
                            "repo",
                            "hypothesis",
                            "clean",
                            "rank",
                            "targets",
                        )
                    },
                )
            )
    save("carriers-summary", summary)
    save("carriers-population", census)
    save("carriers-contrasts", paired)


if __name__ == "__main__":
    audit()
