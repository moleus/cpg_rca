"""Route by per-service observation gaps in a time window with known origin."""

from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from source import save, CODE, duckdb
from train_source import cases, paths
from transfer import table, winner, compare
import sys
import numpy as np


def gap(ts):
    return float(np.max(np.diff(np.r_[0, ts, 90])))


def synth(rng, n):
    # Uniform order-statistic gaps have Dirichlet(1,...,1) law.
    g = rng.exponential(1, (99, n + 1))
    return 90 * g.max(axis=1) / g.sum(axis=1)


def choose(times):
    return {s: (b + 1) / (a + 1) for s, (a, b) in times.items() if b >= 45 and b > a}


def observe(job):
    item, file, seed = job
    k, ds, target, _, _, t, *_ = item
    with duckdb.connect(config={"threads": 1}) as con:
        rows = con.execute(
            """SELECT lower(serviceName),list(startTime-CAST($t AS BIGINT)*1000000 ORDER BY startTime)
            FROM read_parquet($file)
            WHERE length(serviceName)>0 AND startTime>=(CAST($t AS BIGINT)-285)*1000000
              AND startTime<(CAST($t AS BIGINT)+90)*1000000
              AND regexp_matches(operationName,'^(GET|HEAD|PUT|POST|DELETE|PATCH|OPTIONS) /')
            GROUP BY 1 ORDER BY 1""",
            dict(t=t, file=str(file)),
        ).fetchall()
    windows = [{}, {}]
    null = [{} for _ in range(99)]
    rng = np.random.default_rng(seed)
    for service, us in rows:
        ts = np.array(us) * 1e-6
        for i, origin in enumerate([0, -195]):
            a, b, c = np.searchsorted(ts, [origin - 90, origin, origin + 90])
            if b - a < 10:
                continue
            windows[i][service] = (gap(ts[a:b] - origin + 90), gap(ts[b:c] - origin))
            if i == 0:
                pre = synth(rng, b - a)
                post = synth(rng, c - b)
                for j in np.flatnonzero((post >= 45) & (post > pre)):
                    null[j][service] = (post[j] + 1) / (pre[j] + 1)

    def score(scores):
        return int(bool(scores)), winner(scores, target)

    return (
        k,
        ds,
        score(choose(windows[0])),
        score(choose(windows[1])),
        [score(z) for z in null],
    )


def run():
    data = {(r["case"], r["stat"]): int(r["rank"]) for r in table(CODE / "alarm.csv")}
    fixed = {
        r["case"]: r
        for r in table(CODE / "silence.csv")
        if (r["shift"], r["minimum"], r["offset"]) == ("0", "5", "30")
    }
    f = paths()
    output = []
    with ProcessPoolExecutor(2) as pool:
        for k, ds, (flag, ans), (control, sham), null in pool.map(
            observe, [(c, f[c[0]], 20261219 + j) for j, c in enumerate(cases())]
        ):
            mean = data[k, "mean"]
            linked = data[k, "linked_mean"]
            gate = ans if flag else mean
            row = dict(
                case=k,
                dataset=ds,
                scenario=k.rsplit("_", 1)[0],
                mean=mean,
                linked_mean=linked,
                switched=flag,
                gap=ans,
                sham_switch=control,
                sham_target=sham,
                gate=gate,
                gate_linked=ans if flag else linked,
                fixed=fixed[k]["drop"],
            )
            output.append(row)
            row["sim_switch"] = "".join(str(s) for s, r in null)
            row["sim_hit"] = "".join(str(int((r if s else mean) == 1)) for s, r in null)
    save("gate.csv", output)


def report():
    data = table(CODE / "gate.csv")
    assert len(data) == 120
    for ds in ["all", "RE3-TT", "RE2-TT"]:
        rows = [r for r in data if ds == "all" or r["dataset"] == ds]
        print(
            ds,
            len(rows),
            "switch",
            sum(int(r["switched"]) for r in rows),
            "control switch",
            sum(int(r["sham_switch"]) for r in rows),
        )
        for field in ["mean", "linked_mean", "fixed", "gap", "gate", "gate_linked"]:
            print(
                field,
                sum(r[field] == "1" for r in rows),
                "vs mean",
                compare(rows, field, "mean"),
            )
        print("gate_linked vs gate", compare(rows, "gate_linked", "gate"))
        for field in ["sim_switch", "sim_hit"]:
            vals = [sum(int(r[field][j]) for r in rows) for j in range(99)]
            print(field, min(vals), round(sum(vals) / 99, 2), max(vals))


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
