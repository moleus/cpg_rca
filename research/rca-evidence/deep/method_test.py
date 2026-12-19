"""One fixed-budget comparison of exact methods. BM25 is computed across whole projects."""

import json, sys, statistics
from scope import TMP, ROOTS, cases, tree, read, write, groups
from methods import table
from study import choose, combine, raw
from compare import first, display, paired

TAGS = "anchor caller flow nearest all value guard catch argument other_argument param_caller typed_flow typed_nearest extended wider".split()
BASES = "plain named body masked severe literal residue within".split()


def order(text):
    return {
        (a, b): r
        for a, b, r in (map(int, bit.split(":")) for bit in text.split(",") if bit)
    }


def random_top(n, changed, cut=10):
    if not changed:
        return 0.0
    miss = 1.0
    for i in range(min(cut, n)):
        miss *= max(0, n - changed - i) / (n - i)
    return 1 - miss


def run():
    truth = json.loads((TMP / "changed.json").read_bytes())
    rows = []
    cost = []
    for repo in ROOTS:
        rankings = table(TMP / ("methods-" + repo + ".tsv"))
        for case in cases(repo):
            k = case["key"]
            paths = {p: i for i, p in enumerate(tree(case))}
            ref = {(paths[p], start) for p, start, *_ in truth[k]}
            code_ref = {
                (paths[p], start) for p, start, _, _, _, content in truth[k] if content
            }
            n = int(rankings[k]["n"])
            assert n >= len(ref)
            base = {t: order(rankings[k][t]) for t in BASES}
            obs = raw(k)
            methods, files = choose(obs)
            row = dict(
                issue=k,
                repo=repo,
                split=case["split"],
                candidates=n,
                targets=len(ref),
                code_targets=len(code_ref),
                chance1=len(ref) / n,
                chance10=random_top(n, len(ref)),
                has_site=int(bool(obs)),
                direct=int(bool(ref & methods["anchor"].keys())),
                local=int(any(p in files["anchor"] for p, b in ref)),
            )
            v = base["named"]
            result = {
                **base,
                "logging_file": combine(
                    v, {m: 1 / r for m, r in base["within"].items()}
                ),
            }
            result.update({t: combine(v, methods[t]) for t in TAGS})
            row.update({name: first(scores, ref) for name, scores in result.items()})
            row.update(
                {
                    "code_" + t: first(result[t], code_ref)
                    for t in (
                        "named",
                        "anchor",
                        "caller",
                        "flow",
                        "nearest",
                        "logging_file",
                    )
                }
            )
            rows.append(row)
            ceiling = dict(issue=k, repo=repo, split=case["split"])
            strong = set(v)
            for tag in TAGS:
                points = set(methods[tag])
                new = points - strong
                ceiling[tag + "_count"] = len(points)
                ceiling[tag + "_new"] = len(new)
                ceiling[tag + "_possible"] = int(bool(points & ref))
                ceiling[tag + "_additional"] = int(bool(new & ref) and not strong & ref)
            cost.append(ceiling)
    write("exact_methods.csv", rows)
    write("method_coverage.csv", cost)


def report():
    coverage = read("method_coverage.csv")
    for split, data in groups(read("exact_methods.csv")):
        values = sorted(int(r["candidates"]) for r in data)
        print(
            split,
            "N min median max mapped logged direct local",
            len(data),
            min(values),
            statistics.median(values),
            max(values),
            *[
                sum(int(r[k]) > 0 for r in data)
                for k in ["targets", "has_site", "direct", "local"]
            ],
        )
        print(
            "expected random counts Top1 Top10",
            *[
                round(sum(float(r[k]) for r in data), 4)
                for k in ("chance1", "chance10")
            ],
        )
        print("pre-specified pair flow vs nearest", paired(data, "flow", "nearest"))
        display(data, [*BASES, "logging_file", *TAGS], "named")
        print("exclude logger edits")
        sub = [r for r in data if not int(r["direct"])]
        display(
            sub,
            [
                "plain",
                "named",
                "within",
                "logging_file",
                "anchor",
                "caller",
                "flow",
                "nearest",
                "extended",
            ],
            "named",
        )
        print("exclude all files with selected sites")
        sub = [r for r in data if not int(r["local"])]
        display(
            sub,
            ["plain", "named", "logging_file", "caller", "flow", "nearest", "extended"],
            "named",
        )
        print("content hunks only")
        display(
            data,
            [
                "code_" + k
                for k in [
                    "named",
                    "logging_file",
                    "anchor",
                    "caller",
                    "flow",
                    "nearest",
                ]
            ],
            "code_named",
        )
        print(
            "coverage: tickets with signal, distinct methods, any target, target outside text top30 on misses"
        )
        cohort = [r for r in coverage if r["split"] == split]
        for tag in TAGS:
            print(
                tag,
                sum(int(r[tag + "_count"]) > 0 for r in cohort),
                *[
                    sum(int(r[tag + "_" + p]) for r in cohort)
                    for p in ["count", "possible", "additional"]
                ],
            )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
