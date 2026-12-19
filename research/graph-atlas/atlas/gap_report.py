import csv, gzip, json, zipfile
from collections import Counter
from .report import by_key, hit, save, exact

models = (
    "legacy names terms context full context_mix fusion state specific narrow".split()
)
controls = "distant producers hidden mixed names terms full fusion specific".split()


def audit():
    with open("fourth-reviews.csv") as f:
        rows = list(csv.DictReader(f))
    labels = {r["issue"]: r["hypothesis"] for r in rows}
    pairs = by_key("fourth-pairs")
    ranking = by_key("rerank-test")
    assert len(labels) == len(rows)
    assert set(labels) == {k for k, r in ranking.items() if int(r["strict"])}
    assert ranking.keys() == pairs.keys()
    detail = []
    populations = []
    for w in ("dataapps", "frameworks"):
        transfer = by_key("transfer-" + w)
        sub = by_key("substance-" + w)
        bounds = by_key("boundaries-" + w)
        with (
            zipfile.ZipFile("remote-" + w + ".zip") as base,
            zipfile.ZipFile("gaps-test.zip") as features,
        ):
            for k, r in by_key("stages-" + w).items():
                a = ranking[k]
                t = transfer[k]
                assert a["scope"] == r["scope"] == t["scope"]
                assert a["strict"] == r["strict"] == t["strict"]
                assert a["retrieved"] == t["retrieved"]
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
                assert len(gold.intersection(feats)) == int(a["retrieved"])
                chosen = set(json.loads(a["state_top"]))
                actual = gold - set(json.loads(sub[k]["unchanged_keys"]))
                promoted = {
                    name for name, v in feats.items() if v[0] and (v[1] or v[2])
                }
                assert hit(a, "state") <= bool(gold & chosen)
                detail.append(
                    dict(
                        issue=k,
                        repo=r["repo"],
                        hypothesis=labels[k],
                        clean=int(a["clean"]),
                        outside=int(r["outside"]),
                        prior=int(r["prior"]),
                        slice_pool=int(r["retrieved"]),
                        retrieved=int(bool(gold & feats.keys())),
                        complete=int(gold <= feats.keys()),
                        no_change=int(not actual),
                        sliced=int(r["sliced"]),
                        witness=int(a["witness"]),
                        promoted=len(promoted),
                        promoted_gold=len(promoted & gold),
                        promoted_ticket=int(bool(promoted)),
                        keys=int(a["key"]),
                        key_gold=int(a["key_gold"]),
                        **{m: int(r[m]) for m in ("distant", "producers", "hidden")},
                        mixed=int(hit(t, "mixed")),
                        **{m: int(hit(a, m)) for m in models},
                        substantive=int(hit(a, "state") and bool(actual & chosen)),
                        rank=int(a["state"]),
                    )
                )
    assert len(populations) == len(pairs) == len({r["issue"] for r in populations})
    save("gaps-audit", detail)
    summary = []
    paired = []
    census = []
    for pop in ("raw", "clean"):
        allrows = [r for r in populations if pop == "raw" or r["clean"]]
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
        data = [r for r in detail if pop == "raw" or r["clean"]]
        for c in controls:
            count = Counter((r["state"], r[c]) for r in data)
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
            "promotion": [r for r in data if r["promoted"]],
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
    save("gaps-summary", summary)
    save("gaps-population", census)
    save("gaps-contrasts", paired)


if __name__ == "__main__":
    audit()
