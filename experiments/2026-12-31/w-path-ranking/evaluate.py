"""Evaluate all rankers on identical synthetic observations. Only aggregates go in Git."""
import argparse
import csv
from collections import Counter
import hashlib
import json
from math import sqrt
from pathlib import Path
from statistics import mean
from time import process_time_ns

from motifs import N, SIZE, WORLDS, SEED, case, observe
from ranking import ARMS, rank

K = 10
MAIN = "specific"
HERE = Path(__file__).resolve().parent


def fingerprint(obs):
    payload = (obs.anchor, obs.class_hint, obs.candidates,
               [(e.tail, e.head, e.kind, e.alternatives) for e in obs.edges])
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


def predict(obs, rotation):
    """Cyclic arm order mitigates fixed ordering in optional CPU measurements."""
    predictions, timings = {}, {}
    pool = {x[0] for x in obs.candidates}
    for arm in ARMS[rotation:] + ARMS[:rotation]:
        start = process_time_ns()
        pred = rank(obs, arm)
        timings[arm] = process_time_ns() - start
        if len(pred.order) != SIZE or set(pred.order) != pool:
            raise AssertionError("candidate mismatch")
        predictions[arm] = pred
    return predictions, timings


def explain(obs, prediction, node):
    row = next(r for r in obs.candidates if r[0] == node)
    path = prediction.best.get(node)
    details = dict(node=node, text=row[1], rank=prediction.order.index(node)+1)
    if path:
        details.update(steps=path.steps, fanin=path.fanin, denominator=path.denominator)
    else:
        details.update(steps=[], fanin=None, denominator=None)
    return details


def score(obs, predictions, gold):
    """Gold enters only after every ordering and path has been computed."""
    degree = Counter(n for e in obs.edges for n in (e.tail, e.head))
    hubs = {n for n, _, _ in obs.candidates if degree[n] >= 8}
    rivals = hubs - {gold}
    rival = min(rivals, key=lambda n: (-degree[n], n), default=None)
    data = {}
    for arm in ARMS:
        p = predictions[arm]
        pos = p.order.index(gold) + 1
        data[arm] = dict(rank=pos, hit=int(pos <= K), scans=p.scans, expansions=p.expansions,
                         hubs=len(hubs.intersection(p.order[:K])),
                         beats_rival=None if rival is None else int(pos <= p.order.index(rival)))
    return data, gold in hubs, rival


def paired(left, right):
    if not left or len(left) != len(right):
        raise ValueError("unpaired observations")
    delta = [a-b for a, b in zip(left, right)]
    n = len(delta)
    change = mean(delta)
    se = sqrt(sum((d-change)**2 for d in delta) / (n*(n-1))) if n > 1 else None
    interval = [round(100*(change+s*1.96*se), 3) for s in (-1, 1)] if se is not None else None
    return dict(n=n, wins=delta.count(1), losses=delta.count(-1),
                both=sum(a*b for a, b in zip(left, right)),
                neither=sum(1 for a, b in zip(left, right) if not (a or b)),
                delta_pp=round(100*change, 3), mc95_pp=interval)


def summarize(rows, flags, rivals):
    out = {}
    for arm in ARMS:
        values = [r[arm] for r in rows]
        metrics = dict(top1=sum(v["rank"] == 1 for v in values),
                       top10=sum(v["hit"] for v in values),
                       mrr=round(mean(1 / v["rank"] for v in values), 6))
        for key in ("scans", "expansions", "hubs"):
            metrics["mean_"+key] = round(mean(v[key] for v in values), 3)
        metrics["beats_rival"] = sum(v["beats_rival"] or 0 for v in values)
        out[arm] = metrics

    def pairs(subset):
        hits = {arm: [r[arm]["hit"] for r in subset] for arm in ARMS}
        return {arm: paired(hits[MAIN], hits[arm]) for arm in ARMS if arm != MAIN}

    strata = {}
    for flag, key in [(True, "hub"), (False, "nonhub")]:
        selected = [r for r, f in zip(rows, flags) if f == flag]
        if selected:
            strata[key] = pairs(selected)
    return dict(n=len(rows), with_rival=sum(x is not None for x in rivals),
                arms=out, specific_vs=pairs(rows), by_target_degree=strata)


def run(directory):
    directory.mkdir(parents=True, exist_ok=True)
    results = dict(seed=SEED, n_per_world=N, candidates=SIZE, k=K, worlds={})
    with ((directory/"queries.csv").open("w", newline="") as q,
          (directory/"paths.jsonl").open("w") as paths,
          (directory/"cpu.csv").open("w", newline="") as timing):
        keys = ["rank", "hit", "scans", "expansions", "hubs", "beats_rival"]
        csvq, cpu = csv.writer(q), csv.writer(timing)
        csvq.writerow(["world", "query", "input_sha256", "gold", "gold_hub", "rival"] +
                      [a+"_"+k for a in ARMS for k in keys])
        cpu.writerow(["world", "query", *[a+"_ns" for a in ARMS]])
        for wi, world in enumerate(WORLDS):
            rows, flags, rivals = [], [], []
            for i in range(N):
                c, true, independent = case(i)
                obs = observe(i, c, world)
                preds, ns = predict(obs, (i+wi) % len(ARMS))
                gold = independent if world == "null_label" else true
                data, flag, rival = score(obs, preds, gold)
                rows.append(data)
                flags.append(flag)
                rivals.append(rival)
                csvq.writerow([world, i, fingerprint(obs), gold, int(flag), rival] +
                              [data[a][k] for a in ARMS for k in keys])
                cpu.writerow([world, i, *[ns[a] for a in ARMS]])
                main = preds[MAIN]
                audit = dict(world=world, query=i, target=explain(obs, main, gold),
                             winner=explain(obs, main, main.order[0]),
                             rival=None if rival is None else explain(obs, main, rival))
                paths.write(json.dumps(audit, separators=(",", ":")) + "\n")
            results["worlds"][world] = summarize(rows, flags, rivals)
            print(world, {a: results["worlds"][world]["arms"][a]["top10"]
                          for a in ARMS}, flush=True)
    (directory/"metrics.json").write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="directory outside experiment")
    target = parser.parse_args().out.resolve()
    if target.is_relative_to(HERE):
        parser.error("keep synthetic query outputs outside the experiment")
    run(target)
