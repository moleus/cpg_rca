import csv, json, math
from pathlib import Path
from collections import Counter

folder = Path("results")
models = (
    "bm25 local graph rotated context diffuse placebo mixed plain learned blend".split()
)


def read(name):
    with (folder / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def by_key(name):
    data = read(name)
    keyed = {r["issue"]: r for r in data}
    assert len(keyed) == len(data)
    return keyed


def save(name, data):
    with (folder / (name + ".csv")).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def hit(r, k, budget=10):
    return 0 < int(r[k]) <= budget


def exact(w, l):
    n = w + l
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(w, l) + 1)) / 2**n)


def summarize(name, data):
    wins = sum(hit(r, "blend") and not hit(r, "bm25") for r in data)
    losses = sum(hit(r, "bm25") and not hit(r, "blend") for r in data)
    return dict(
        group=name,
        n=len(data),
        mapped=sum(int(r["gold"]) > 0 for r in data),
        anchors=sum(int(r["direct"]) for r in data),
        focus=sum(int(r["focus_gold"]) > 0 for r in data),
        **{m: sum(hit(r, m) for r in data) for m in models},
        top1=sum(hit(r, "blend", 1) for r in data),
        top5=sum(hit(r, "blend", 5) for r in data),
        wins=wins,
        losses=losses,
        p=round(exact(wins, losses), 8),
    )


def project(repo, n):
    base = by_key(repo)
    learned = by_key(repo + "-learned")
    paths = by_key(repo + "-paths")
    spans = by_key(repo + "-boundaries")
    typed = by_key(repo + "-typed")
    data = [
        json.loads(line)
        for line in (folder / (repo + ".jsonl")).read_text().splitlines()
    ]
    assert len(base) == len(data) == len({r["fix"] for r in base.values()}) == n
    assert (
        base.keys()
        == learned.keys()
        == paths.keys()
        == spans.keys()
        == typed.keys()
        == {p["issue"] for p in data}
    )
    proofs = [
        json.loads(line)
        for line in (folder / (repo + "-proofs.jsonl")).read_text().splitlines()
    ]
    assert len(proofs) == n and {p["issue"] for p in proofs} == base.keys()
    stages = Counter()
    for proof in proofs:
        assert len(proof["top"]) == len(set(proof["top"])) == 10
        assert all(path["path"] for path in proof["paths"])
        stages.update(
            dict(paths=len(proof["paths"]), with_paths=int(bool(proof["paths"])))
        )
    for p in data:
        k = p["issue"]
        r = base[k]
        j = spans[k]
        t = typed[k]
        a = paths[k]
        assert t["mapped"] == r["gold"]
        assert int(a["weak_log_support"]) <= int(a["exclusive"])
        assert int(a["exclusive"]) + int(a["compatible"]) == int(a["pairs"])
        assert (
            j["common_gold"]
            == j["javac_gold"]
            == j["ts_gold"]
            == r["retained"]
            == r["gold"]
        )
        assert j["common"] == j["tree_sitter"] == j["javac"]
        assert int(r["methods"]) == int(r["distinct"]) >= int(r["focus"])
        assert len(p["gold"]) == int(r["gold"])
        assert int(r["direct"]) == int(any(x in p["gold"] for x in p["seeds"]))
        top = json.loads(learned[k]["top"])
        assert len(top) == 10
        r.update({m: learned[k][m] for m in ("plain", "learned", "blend")})
        for m, slate in [("graph", p["top"]), ("blend", top)]:
            rank = next((i for i, x in enumerate(slate, 1) if x in p["gold"]), 0)
            if hit(r, m):
                assert 0 < rank <= int(r[m])
            if not rank:
                assert not hit(r, m)
        assert (r["focus_gold"] == "0") == (r["blend"] == "0")
        assert 0 <= int(r["focus_gold"]) <= int(r["gold"])
        stages.update(
            {
                f: int(r[f])
                for f in (
                    "files",
                    "methods",
                    "parse_errors",
                    "gold",
                    "retained",
                    "focus_gold",
                    "unmapped",
                    "hunks",
                )
            }
        )
        stages.update(
            {f: int(j[f]) for f in ("targets", "common", "javac_errors", "ts_errors")}
        )
        stages.update(
            {f: int(a[f]) for f in ("pairs", "exclusive", "weak_log_support")}
        )
        stages.update(
            {
                f: int(hit(t, f))
                for f in ("base", "typed", "control", "slice_hit", "call_hit")
            }
        )
        stages.update(
            dict(
                typed_mapped=int(t["mapped"]),
                typed_wins=int(hit(t, "typed") and not hit(t, "base")),
                typed_losses=int(not hit(t, "typed") and hit(t, "base")),
                oracle=int(any(hit(r, m) for m in models)),
                with_target=int(int(r["gold"]) > 0),
                in_focus=int(int(r["focus_gold"]) > 0),
                focus_miss=int(int(r["gold"]) > 0 and not int(r["focus_gold"])),
                ranking_miss=int(int(r["focus_gold"]) > 0 and not hit(r, "blend")),
                no_label=int(r["gold"] == "0"),
                success=int(hit(r, "blend")),
            )
        )
    assert (
        stages["no_label"]
        + stages["focus_miss"]
        + stages["ranking_miss"]
        + stages["success"]
        == n
    )
    return list(base.values()), stages


def main():
    overlap = by_key("overlap")
    assert len(overlap) == 25308
    groups = {}
    stages = {}
    for repo, n in [("kafka", 240), ("zookeeper", 62), ("flink", 301)]:
        data, stages[repo] = project(repo, n)
        groups[repo] = data
        assert {r["issue"] for r in data} == {
            k for k, r in overlap.items() if r["repo"] == repo and r["logs"] == "1"
        }
        if repo != "kafka":
            assert not any(
                int(overlap[r["issue"]][f])
                for r in data
                for f in ("atlas", "order", "fix", "parent")
            )
    groups["transfer"] = groups["zookeeper"] + groups["flink"]
    stages["transfer"] = Counter(stages["zookeeper"])
    stages["transfer"].update(stages["flink"])
    signals = by_key("signals")
    assert set(signals) == {
        r["issue"] for repo in ["kafka", "transfer"] for r in groups[repo]
    }
    for r in signals.values():
        assert r["exact_other"] == r["normalized_other"] == "0"
        if r["project"] == "kafka":
            assert r["lines_other"] == "0"
    dates = by_key("chronology")
    assert dates.keys() == signals.keys()
    for r in dates.values():
        assert r["commit_before"] == "0"
    early = [r for r in groups["transfer"] if int(dates[r["issue"]]["parent_before"])]
    print("Parent predates report", len(early), sum(hit(r, "blend") for r in early))
    expanded = []
    for repo in ["zookeeper", "flink"]:
        all_scores = by_key(repo + "-all")
        assert all_scores.keys() == {r["issue"] for r in groups[repo]}
        for r in groups[repo]:
            full = all_scores[r["issue"]]
            assert full["scored"] == r["methods"] and full["retained"] == r["gold"]
            assert full["focus"] == r["focus"]
            for model in ["plain", "learned", "blend"]:
                assert full["check_" + model] == r[model]
            assert len(json.loads(full["top"])) == 10
        expanded.append(
            dict(
                group=repo,
                scored=sum(int(r["scored"]) for r in all_scores.values()),
                **{
                    m: sum(hit(r, m) for r in all_scores.values())
                    for m in ["plain", "learned", "blend"]
                },
                gained=sum(
                    hit(all_scores[r["issue"]], "blend") and not hit(r, "blend")
                    for r in groups[repo]
                ),
                lost=sum(
                    hit(r, "blend") and not hit(all_scores[r["issue"]], "blend")
                    for r in groups[repo]
                ),
            )
        )
    save("exhaustive", expanded)
    controls = read("negative")
    assert len(controls) == 3630
    null = []
    for seed in range(10):
        sample = [r for r in controls if int(r["seed"]) == seed]
        assert {r["issue"] for r in sample} == {r["issue"] for r in groups["transfer"]}
        null.append(sum(hit(r, "blend") for r in sample))
    print("Permuted training labels", null)
    report = []
    for name, data in groups.items():
        for label, subset in [
            ("", data),
            ("-mapped", [r for r in data if int(r["gold"])]),
            ("-indirect", [r for r in data if int(r["gold"]) and not int(r["direct"])]),
            ("-no-frames", [r for r in data if int(r["frames"]) == 0]),
            ("-single", [r for r in data if int(r["gold"]) == 1]),
        ]:
            report.append(summarize(name + label, subset))
    save("metrics", report)
    save("stages", [dict(group=k, **v) for k, v in stages.items()])
    orig = by_key("coverage")
    rebuilt = by_key("reconstruction")
    final = by_key("universe")
    assert orig.keys() == rebuilt.keys() == final.keys() and len(orig) == 1018
    for k, r in rebuilt.items():
        u = final[k]
        assert int(r["drift"]) == 0 and u["after"] == u["gold"] == r["gold"]
        assert (
            int(r["mapped"])
            >= int(r["precap"])
            >= int(r["capped"])
            >= int(r["reserved"])
        )
        assert u["original"] == r["methods"] and u["before"] == r["mapped"]
        assert (
            int(r["archived"]) > 0
            if int(orig[k]["saved_hit"])
            else not int(r["archived"])
        )
        assert int(u["available"]) == int(u["tail"]) + int(u["positive"])
        assert int(u["after"]) == int(u["before"]) + int(u["repaired"])
    assert final["DRILL-6530"]["repaired"] == "2"
    assert sum(int(r["after"]) for r in final.values()) == 3572
    print(
        "First losses",
        Counter(
            next((f for f in ["mapped", "precap", "capped"] if not int(r[f])), "saved")
            for r in rebuilt.values()
        ),
    )
    print(
        "Archived stages",
        {
            f: sum(int(r[f]) > 0 for r in rebuilt.values())
            for f in ("mapped", "reserved", "precap", "capped", "archived", "drift")
        },
    )
    print(
        "Inventory",
        {
            f: sum(int(r[f]) for r in final.values())
            for f in ("gold", "before", "after", "repaired")
        },
    )
    print(
        "Historical top ten",
        {
            f: sum(hit(r, f) for r in final.values())
            for f in ("old", "lexical", "fusion")
        },
    )
    print("Transfer", report[15])


if __name__ == "__main__":
    main()
