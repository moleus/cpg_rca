"""Re-run the same models against the report as opened. See CLOCK.md.
Run each subcommand in a new interpreter so readers always see the appropriate roots.
"""

import json, sys, os, subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from scope import (
    TMP,
    BASE,
    ROOTS,
    FRESH,
    cases,
    tree,
    read,
    write,
    root,
    groups,
    load,
    labels,
)
import inputs
from compare import lexical, display, first

STAGE = TMP / "asof"
STAGE.mkdir(exist_ok=True)
SAVE = Path.cwd()
CODE = Path(__file__).resolve()


def prepare():
    if FRESH:
        import temporal, views

        temporal.generate(tuple(ROOTS))
        views.make()
    old = {x["issue"]: x for x in read("earlier.csv")}
    versions = json.loads((TMP / "rewound.json").read_bytes())
    original = json.loads((TMP / "logs.json").read_bytes())
    selected = [
        dict(c, parent=old[c["key"]]["earlier"])
        for c in cases()
        if old[c["key"]]["earlier"]
    ]
    write(STAGE / "sample.csv", selected)
    all_rows = {c["key"]: versions.get(c["key"], [[]])[0] for c in selected}
    (STAGE / "logs.json").write_text(json.dumps(all_rows))
    print(
        "available",
        len(selected),
        "original events",
        sum(map(len, all_rows.values())),
        flush=True,
    )
    for project in ROOTS:
        # Source-only cache reused across both runs. Every lookup is filtered on snapshot.
        exact = STAGE / (project + ".sqlite")
        if not exact.exists():
            import shutil

            tmp = exact.with_suffix(".copy")
            shutil.copyfile(TMP / exact.name, tmp)
            tmp.rename(exact)
    assert set(all_rows) <= set(original)


def stage():
    inputs.HERE = STAGE
    inputs.TMP = STAGE
    os.chdir(STAGE)


def extract(project):
    stage()
    import index_java, match, routing, symbols

    with ProcessPoolExecutor(int(os.environ.get("WORKERS", "2"))) as pool:
        index_java.build_index(project, pool)
    if not (STAGE / (project + ".symbols")).exists():
        symbols.build(project)
    match.run(project)
    routing.run(project)


def fresh_text():
    assert FRESH
    from fresh.lexical import rank

    for repo in ROOTS:
        rank(repo, TMP / "views.tsv", TMP / ("opening-" + repo + ".tsv"))
    stage()
    for repo in ROOTS:
        rank(repo, TMP / "views.tsv", STAGE / ("opening-" + repo + ".tsv"))


def evaluate():
    import study

    versions = {x["issue"]: x for x in read("earlier.csv")}
    history = {x["issue"]: x for x in read("chronology.csv")}
    data = labels()
    if FRESH:
        prior = lexical([STAGE / ("opening-" + r + ".tsv") for r in ROOTS])
        lex = load("opening")
    else:
        prior = lexical([TMP / "earlier" / repo / "ranks.tsv" for repo in ROOTS])
        lex = load()
    retrospective = {
        r["issue"]: r
        for group in sorted({c["split"] for c in cases()})
        for r in read("files_" + group + ".csv")
    }
    out = []
    for c in cases():
        k = c["key"]
        v, h = versions[k], history[k]
        seen = bool(v["earlier"]) and h["status"] == "verified"
        gold = set(json.loads(data[k]["paths"]))
        oldpaths = tree(dict(c, parent=v["earlier"])) if v["earlier"] else {}
        newpaths = tree(c)
        then = {i for i, p in enumerate(oldpaths) if p in gold}
        now = {i for i, p in enumerate(newpaths) if p in gold}
        row = dict(
            issue=k,
            repo=c["repo"],
            split=c["split"],
            observed=int(seen),
            events=h["original"],
            visible=int(bool(then)),
            unchanged=int(all(newpaths[p] == oldpaths.get(p) for p in gold)),
            code_same=v["same"],
            log_same=h["same_open"],
        )
        row.update(
            {
                "today_" + tag: int(retrospective[k][tag])
                for tag in ("bm25", "caller", "flow", "nearest", "anchor")
            }
        )
        row["open_logs"] = first(lex[k]["opened"], now)
        row["open_code"] = first(prior.get(k, {}).get("full", {}), then)
        base = prior.get(k, {}).get("opened", {})
        row["bm25"] = first(base, then)
        assert row["today_bm25"] == first(lex[k]["full"], now)
        obs = (
            json.loads((STAGE / "routes" / (k + ".json")).read_bytes())
            if v["earlier"]
            else []
        )
        if not seen:
            assert not obs and not base
        _, signals = study.choose(obs)
        row["sites"] = len(obs)
        for tag in (
            "caller",
            "flow",
            "nearest",
            "anchor",
            "value",
            "guard",
            "typed_flow",
            "typed_nearest",
            "returned",
            "extended",
        ):
            row[tag] = first(study.combine(base, signals[tag]), then)
        out.append(row)
    write("asof.csv", out)


def summary():
    for split, data in groups(read("asof.csv")):
        seen = [r for r in data if int(r["observed"])]
        print(
            split,
            "all, validated, any logs, matching site, visible path, unchanged files",
            len(data),
            len(seen),
            sum(int(r["events"]) > 0 for r in seen),
            sum(int(r["sites"]) > 0 for r in seen),
            sum(int(r["visible"]) for r in seen),
            sum(int(r["unchanged"]) for r in seen),
        )
        display(data, ["bm25", "caller", "anchor", "flow", "nearest"], "bm25")
        display(
            seen,
            [
                "today_bm25",
                "today_caller",
                "open_logs",
                "open_code",
                "bm25",
                "caller",
                "anchor",
                "flow",
                "nearest",
            ],
            "today_bm25",
        )
        display(
            seen,
            [
                "bm25",
                "caller",
                "flow",
                "nearest",
                "typed_flow",
                "typed_nearest",
                "returned",
                "extended",
            ],
            "nearest",
        )
        print("both version and printed events available, touched blobs unchanged")
        display(
            [r for r in seen if int(r["events"]) > 0 and int(r["unchanged"])],
            ["today_bm25", "bm25", "caller", "flow", "nearest"],
            "bm25",
        )


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["prepare"]:
        prepare()
    elif args == ["text"]:
        fresh_text()
    elif args and args[0] == "one":
        extract(args[1])
    elif args == ["extract"]:
        for repo in ROOTS:
            subprocess.run(
                [sys.executable, "-u", str(CODE), "one", repo],
                cwd=CODE.parent,
                check=True,
            )
    else:
        if "--run" in args:
            evaluate()
        summary()
