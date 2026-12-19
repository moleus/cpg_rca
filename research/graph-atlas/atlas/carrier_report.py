from contextlib import ExitStack
import csv, gzip, json, zipfile
from collections import Counter
from .report import by_key, hit, save, exact


def audit(scenarios=False, receivers=False):
    if receivers:
        from .receiver_rank import methods as models
        from .receiver_features import channels

        scenarios = True
        dataset, prefix_name, waves, primary = (
            "eighth",
            "receivers",
            ("analytics", "applications"),
            "initialized",
        )
    elif scenarios:
        from .scenario_rank import methods as models

        dataset, prefix_name, waves, primary = (
            "seventh",
            "scenarios",
            ("engines", "tooling"),
            "upstream",
        )
    else:
        models = "selective soft only boundary wide stream retained light".split()
        dataset, prefix_name, waves, primary = (
            "sixth",
            "carriers",
            ("libraries", "containers"),
            "light",
        )
    controls = ["mixed", "producers", *(m for m in models if m != primary)]
    with open(dataset + "-reviews.csv") as f:
        rows = list(csv.DictReader(f))
    labels = {r["issue"]: r["hypothesis"] for r in rows}
    pairs = by_key(dataset + "-pairs")
    ranking = by_key(prefix_name + "-test")
    assert len(labels) == len(rows)
    assert set(labels) == {k for k, r in ranking.items() if int(r["strict"])}
    assert ranking.keys() == pairs.keys()
    detail = []
    populations = []
    for w in waves:
        transfer = by_key("transfer-" + w)
        sub = by_key("substance-" + w)
        bounds = by_key("boundaries-" + w)
        with (
            zipfile.ZipFile("remote-" + w + ".zip") as base,
            zipfile.ZipFile(f"gaps-{dataset}.zip") as features,
            zipfile.ZipFile("producer-" + w + ".zip") as producer,
            zipfile.ZipFile(f"valueflow-{dataset}.zip") as value_archive,
            zipfile.ZipFile(
                f"carriers-{dataset}.zip" if scenarios else "carriers-test.zip"
            ) as links,
            ExitStack() as context,
        ):
            if scenarios:
                tag = dataset if receivers else "test"
                tests = context.enter_context(zipfile.ZipFile(f"scenarios-{tag}.zip"))
                slices = context.enter_context(zipfile.ZipFile(f"slices-{tag}.zip"))
                if receivers:
                    extended = context.enter_context(
                        zipfile.ZipFile("receivers-eighth.zip")
                    )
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
                extra = json.loads(
                    gzip.decompress(value_archive.read("valueflow/" + prefix))
                )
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
                extras = {}
                if scenarios:
                    assert len(gold & pool) == int(a["old_targets"])
                    assert len(pool) == int(a["old_pool"])
                    extras["carriers"] = int(bool(gold & pool))
                    extras["carrier_shared"] = int(
                        any(v[4] for v in graph["values"].values())
                    )
                    s = json.loads(gzip.decompress(tests.read("scenarios/" + prefix)))
                    g = json.loads(gzip.decompress(slices.read("slices/" + prefix)))
                    assert not pool.intersection(s["added"])
                    pool.update(s["added"])
                    assert not (masked | set(graph["frames"])) & pool
                    assert (s["values"].keys() | g["values"].keys()) <= pool
                    for src, cols, stem in (
                        (
                            s,
                            "call typed count before_root after_root write_read read_write child class weight",
                            "test",
                        ),
                        (
                            g,
                            "path computes logger guard writer checked consistent opposed cross",
                            "flow",
                        ),
                    ):
                        for idx, col in enumerate(cols.split()):
                            if col in ("weight", "count"):
                                continue
                            values = {j for j, v in src["values"].items() if v[idx] > 0}
                            feature = stem + "_" + col
                            assert int(a[feature]) == len(values)
                            assert int(a[feature + "_gold"]) == len(values & gold)
                            extras[feature] = int(bool(values))
                            extras[feature + "_gold"] = int(bool(values & gold))
                    if receivers:
                        e = json.loads(
                            gzip.decompress(extended.read("receivers/" + prefix))
                        )
                        assert e["values"].keys() <= pool
                        for idx, col in enumerate(channels):
                            feature = "path_" + col
                            values = {j for j, v in e["values"].items() if v[idx] > 0}
                            assert int(a[feature]) == len(values) and int(
                                a[feature + "_gold"]
                            ) == len(values & gold)
                            extras[feature] = int(bool(values))
                            extras[feature + "_gold"] = int(bool(values & gold))
                    extras.update(
                        seeded=int(bool(int(a["seed_count"]))),
                        omitted=int(a["omitted"]),
                        matched=int(bool(int(a["matched"]))),
                        test_any_gold=int(bool(int(a["test_any_gold"]))),
                    )
                assert len(gold & pool) == int(a["retrieved"])
                assert len(pool) == int(a["pool"])
                chosen = set(json.loads(a[primary + "_top"]))
                actual = gold - set(json.loads(sub[k]["unchanged_keys"]))
                assert hit(a, primary) <= bool(gold & chosen)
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
                        **extras,
                        retrieved=int(bool(gold & pool)),
                        complete=int(gold <= pool),
                        missing=int(not (gold & pool)),
                        rank_miss=int(bool(gold & pool) and not hit(a, primary)),
                        no_change=int(not actual),
                        sliced=int(r["sliced"]),
                        witness=int(a["witness"]),
                        **{
                            m: int(bool(int(a[m])))
                            for m in "any_path any_path_gold nested nested_gold shared shared_gold retain retain_gold alias alias_gold mutation mutation_gold stream_write stream_write_gold boundary_write boundary_write_gold persist".split()
                            if m not in models
                        },
                        **{m: int(r[m]) for m in ("distant", "producers", "hidden")},
                        mixed=int(hit(t, "mixed")),
                        **{m: int(hit(a, m)) for m in models},
                        substantive=int(hit(a, primary) and bool(actual & chosen)),
                        rank=int(a[primary]),
                    )
                )
    assert len(populations) == len(pairs) == len({r["issue"] for r in populations})
    save(prefix_name + "-audit", detail)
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
            count = Counter((r[primary], r[c]) for r in data)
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
    save(prefix_name + "-summary", summary)
    save(prefix_name + "-population", census)
    save(prefix_name + "-contrasts", paired)


if __name__ == "__main__":
    audit()
