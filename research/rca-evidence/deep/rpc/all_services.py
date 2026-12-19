"""Log-only reference across every RE2/RE3 case including the missing log case.
Original production score functions, no per-application matching rules.
"""

import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from source import get, save, duckdb, CODE, COLUMNS
from transfer import winner, metrics, table
from eval.rca_rank import ERROR, FRAME, log_scores, fuse, SIGNALS


def inventory():
    p, _ = get(
        "cases.parquet",
        "ec0008c90d0c97076bc98370ac824c3c5a49be95d00bd6d6044ea8061861d271",
    )
    return duckdb.execute(
        "select "
        + COLUMNS
        + " from read_parquet(?) where suite in ('RE2','RE3') order by 1",
        [str(p)],
    ).fetchall()


def files():
    manifest = CODE / "all_logs.csv"
    if manifest.exists():
        return {
            r["path"].split("/")[0]: get(r["path"], r["sha256"], r["bytes"])[0]
            for r in table(manifest)
        }
    items = [x for x in inventory() if x[6]]
    rows = []
    paths = {}
    with ThreadPoolExecutor(4) as pool:
        for i, (path, r) in enumerate(
            pool.map(lambda x: get(x[0] + "/logs.parquet"), items), 1
        ):
            rows.append(r)
            paths[items[i - 1][0]] = path
            if not i % 20:
                print(i, "downloaded", file=sys.stderr, flush=True)
    save("all_logs.csv", rows)
    return paths


def reference(group):
    scores = log_scores(group)
    return fuse([scores[k] for k in SIGNALS])


def one(job):
    item, file = job
    k, ds, target, fault, repeat, t, total, _, start, end = item
    stats = {
        mode: defaultdict(Counter)
        for mode in ("actual", "post_only", "first_line", "no_frame", "sham")
    }
    if total:
        with duckdb.connect(config={"threads": 1}) as con:
            n = con.execute(
                "select count(*) from read_parquet(?)", [str(file)]
            ).fetchone()[0]
            assert n == total
            query = """select case when timestamp<? then 0 when timestamp<? then 1 when timestamp<? then 2 when timestamp<? then 3 else 4 end,
               container_name, coalesce(message,''), count(*)
               from read_parquet(?) where timestamp>=? and timestamp<? group by all"""
            # Real [t-300,t+300), sham [t-620,t-20)
            data = con.execute(
                query, [t - 320, t - 300, t - 20, t, str(file), t - 620, t + 300]
            ).fetchall()

        def add(group, side, s, n, error, stack):
            r = stats[group][s]
            r[side] += n
            if error or stack:
                r["errors_" + side] += n
            if stack:
                r["stacks_" + side] += n

        for period, s, m, n in data:
            if not s:
                continue
            stack = bool(FRAME.search(m))
            err = bool(ERROR.search(m))
            if period <= 2:
                add("sham", "before" if period == 0 else "after", s, n, err, stack)
            if period < 2:
                continue
            side = "before" if period < 4 else "after"
            add("actual", side, s, n, err, stack)
            if side == "after":
                add("post_only", side, s, n, err, stack)
            add("first_line", side, s, n, bool(ERROR.search(m.split("\n")[0])), False)
            if not stack:
                add("no_frame", side, s, n, err, False)
    p = stats["actual"]
    scores = log_scores(p)
    methods = {name: reference(g) for name, g in stats.items()}
    for name in (
        "error_count",
        "error_change",
        "stack_change",
        "volume_change",
        "volume_drop",
    ):
        methods[name] = scores[name]
    methods["omit_stack"] = fuse([scores["error_change"], scores["volume_change"]])

    def count(field):
        return sum(r[field] for r in p.values())

    record = dict(
        case=k,
        dataset=ds,
        scenario=k.rsplit("_", 1)[0],
        service=target,
        fault=fault,
        repeat=repeat,
        complete=int(t - 300 >= start and t + 299 <= end),
        has_logs=int(total > 0),
        services=len(p),
        target_present=int(target in p),
        pre=count("before"),
        post=count("after"),
        stack_before=count("stacks_before"),
        stack_after=count("stacks_after"),
        error_before=count("errors_before"),
        error_after=count("errors_after"),
    )
    record.update({name: winner(score, target) for name, score in methods.items()})
    return record


def run():
    data = inventory()
    paths = files()
    rows = []
    with ProcessPoolExecutor(2) as pool:
        for i, r in enumerate(
            pool.map(one, [(item, paths.get(item[0])) for item in data]), 1
        ):
            rows.append(r)
            if not i % 20:
                print(i, "evaluated", file=sys.stderr, flush=True)
    save("all_cases.csv", rows)


def report():
    data = table(CODE / "all_cases.csv")
    assert len(data) == 360
    old = {
        (r["case"], r["mode"]): r
        for tag in ["base", "sensitivity"]
        for r in table(CODE / (tag + ".csv"))
    }
    for r in data:
        if r["dataset"].endswith("OB"):
            for tag in ("post_only", "no_frame", "first_line", "sham", "actual"):
                assert (
                    r[tag] == old[r["case"], "base" if tag == "actual" else tag]["logs"]
                ), (r["case"], tag)
    print("independently verified 600 OB ranks")
    for ds in sorted(set(r["dataset"] for r in data)):
        rows = [r for r in data if r["dataset"] == ds]
        print(
            ds,
            len(rows),
            "scenarios",
            len(set(r["scenario"] for r in rows)),
            "available, target present, stack before, after",
            *[
                sum(int(x[field]) > 0 for x in rows)
                for field in (
                    "has_logs",
                    "target_present",
                    "stack_before",
                    "stack_after",
                )
            ],
        )
        print("target prior", Counter(r["service"] for r in rows))
        print(
            "random over observed, expected hits",
            round(
                sum(
                    int(r["target_present"]) / max(1, int(r["services"])) for r in rows
                ),
                2,
            ),
        )
        for tag in list(rows[0])[list(rows[0]).index("actual") :]:
            print(tag, *metrics(rows, tag))


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
