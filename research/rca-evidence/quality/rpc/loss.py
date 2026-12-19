"""Information loss sensitivity. No fitted model and identical case denominators."""

import sys, json
from pathlib import Path
from collections import defaultdict, Counter
from concurrent.futures import ProcessPoolExecutor
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import read, write, OLD, ROOT
from all_services import files, inventory, reference
from source import duckdb, OB
from transfer import winner, calc, schema
from eval.rca_rank import ERROR, FRAME

DIR = ROOT / "rpc"
DRAWS = 100
CLIP = [64, 128, 512, 2000]
MODES = [
    "actual",
    "single",
    "first_line",
    "drop_blank",
    "no_pre",
    "remove60",
    "symmetric60",
    "silent",
    "error_only",
    *["limit" + str(n) for n in CLIP],
]


def category(m):
    if FRAME.search(m):
        return 2
    if ERROR.search(m):
        return 1
    return 0


def rank(data, target):
    group = {}
    for s, (a, b, c, d, e, f) in data.items():
        if a + b + c + d + e + f:
            group[s] = dict(
                before=a + b + c,
                after=d + e + f,
                errors_before=b + c,
                errors_after=e + f,
                stacks_before=c,
                stacks_after=f,
                novel_errors=0,
            )
    return winner(reference(group), target)


def one(job):
    item, file, seed, proto = job
    k, ds, target, _, _, t, *_ = item
    rnd = np.random.default_rng(seed)
    scores = {name: defaultdict(lambda: [0] * 6) for name in MODES}
    use_rpc = ds.endswith("OB")
    extra = (
        {
            tag: [Counter(), Counter()]
            for tag in [
                "actual",
                "single",
                "limit64",
                "limit128",
                "limit512",
                "limit2000",
            ]
        }
        if use_rpc
        else {}
    )
    if file:
        with duckdb.connect(config={"threads": 1}) as con:
            groups = con.execute(
                """SELECT timestamp>=? AS post, timestamp>=? AND timestamp<? AS middle,
                container_name,coalesce(message,'') AS m,count(*) FROM read_parquet(?)
                WHERE timestamp>=? AND timestamp<? AND length(container_name)>0 GROUP BY ALL""",
                [t, t - 60, t + 60, str(file), t - 300, t + 300],
            ).fetchall()
        for post, near, s, m, n in groups:
            offset = 3 * post
            full = category(m)
            first = m.partition("\n")[0]
            is_first = not (len(m) > len(first))
            single = full if is_first else category(first)
            scores["actual"][s][offset + full] += n
            scores["single"][s][offset + single] += n
            scores["first_line"][s][
                offset + (single if single != 2 else int(bool(ERROR.search(first))))
            ] += n
            if m.strip():
                scores["drop_blank"][s][offset + full] += n
            if post:
                scores["no_pre"][s][offset + full] += n
            if not (post and near):
                scores["remove60"][s][offset + full] += n
            if not near:
                scores["symmetric60"][s][offset + full] += n
            if s != target:
                scores["silent"][s][offset + full] += n
            if full:
                scores["error_only"][s][offset + full] += n
            if use_rpc:
                extra["actual"][post][s, m] += n
                extra["single"][post][s, first] += n
            for cut in CLIP:
                name = "limit" + str(cut)
                # Re-test the clipped message. Word boundaries can change.
                cat = full if len(m) <= cut else category(m[:cut])
                scores[name][s][offset + cat] += n
                if use_rpc:
                    extra[name][post][s, m[:cut]] += n
    result = dict(case=k, dataset=ds, scenario=k.rsplit("_", 1)[0], service=target)
    for name in MODES:
        result[name] = rank(scores[name], target)
    rpc = []
    if use_rpc:
        catalog = json.loads((OB / "cat.json").read_text())
        for tag, (before, after) in extra.items():
            arrays = [
                sorted((s, m, n) for (s, m), n in grp.items())
                for grp in [before, after]
            ]
            _, engines, _ = calc(catalog, proto, *arrays)
            entry = dict(
                case=k,
                dataset=ds,
                scenario=result["scenario"],
                mode=tag,
                **{
                    name: winner(engines[name], target)
                    for name in ["logs", "scope", "proto", "all_rpc"]
                },
            )
            assert result[tag] == entry["logs"], (k, tag)
            rpc.append(entry)
    names = sorted(scores["actual"])
    vals = [scores["actual"][s] for s in names]
    trials = []
    for keep in [0.75, 0.5, 0.25, 0.10, 0.01]:
        draws = rnd.binomial(
            np.array(vals, dtype=int).reshape((-1, 6)),
            keep,
            size=(DRAWS, len(names), 6),
        )
        xs = [rank(dict(zip(names, a.tolist())), target) for a in draws]
        trials.append(
            dict(
                case=k,
                dataset=ds,
                scenario=result["scenario"],
                keep=keep,
                top1=xs.count(1),
                draws=DRAWS,
                missing=xs.count(0),
                hits="".join(str(int(x == 1)) for x in xs),
            )
        )
    return result, rpc, trials


def run():
    data = inventory()
    f = files()
    proto = schema()
    out = []
    rpc = []
    trials = []
    prior = {r["case"]: r for r in read(OLD / "all_cases.csv")}
    with ProcessPoolExecutor(2) as pool:
        for i, (r, p, t) in enumerate(
            pool.map(
                one, [(c, f.get(c[0]), 20261219 + j, proto) for j, c in enumerate(data)]
            ),
            1,
        ):
            old = prior[r["case"]]
            assert all(
                int(old[x]) == r[y]
                for x, y in [
                    ("actual", "actual"),
                    ("first_line", "first_line"),
                    ("post_only", "no_pre"),
                ]
            ), r["case"]
            out.append(r)
            rpc.extend(p)
            trials.extend(t)
            if not i % 20:
                print(i, file=sys.stderr, flush=True)
    write(DIR / "loss.csv", out)
    write(DIR / "rpc_loss.csv", rpc)
    write(DIR / "sample.csv", trials)


if __name__ == "__main__":
    run()
