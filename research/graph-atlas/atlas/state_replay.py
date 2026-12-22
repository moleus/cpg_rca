"""Replay state evidence on complete historical snapshots and intake 20."""

import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from atlas.distance_replay import MASS, SRC, recover
from atlas.distant_transfer import replay
from atlas.state_links import ARMS, combine
from atlas.twentieth_policy import apply
from whole.body_signal import observe
from whole.path_mass import worst
from whole.pm_evaluate import ranks
from whole.pm_seal import RESULTS, batches, independent_worst
from whole.routes_extract import OUT, WAVES, keyed, load, read, sha, write

DEST = RESULTS / "state-replay"
MODELS = ("registered", "distant", *ARMS)
HISTORY = RESULTS / "distant-fit"
RECENT = RESULTS / "fit-transfer20"


def history(lab, wave, inventory):
    refs = keyed(OUT / "inventory.csv")
    verified = keyed(HISTORY / "receipts.csv")
    depths = {}
    for graph, raw in load(lab, None, wave, set(inventory)):
        k = graph["issue"]
        inv = inventory[k]
        assert graph["view"] == "all" and graph["sha256"] == refs[k]["compressed"]
        assert graph["digest"] == inv["graph"] == refs[k]["graph"]
        assert raw.endswith(b"D\t" + inv["graph"].encode() + b"\n") and sha(raw) == refs[k]["stream"]
        assert int(graph["methods"]) == int(inv["methods"])
        depths[k] = recover(raw, int(inv["methods"]))
    assert depths.keys() == inventory.keys()
    with (SRC / "ranks.xz").open("rb") as f:
        for k, rows in batches(wave, set(depths)):
            inv = inventory[k]
            d = depths.pop(k)
            order = sha("".join("\t".join(r[:3]) + "\n" for r in rows).encode())
            assert order == inv["order"] and len(rows) == int(inv["pool"])
            f.seek(int(inv["registered_offset"]))
            base = ranks(f, inv, "registered")[MASS.index("base")].copy().astype("<i4")
            assert sha(base.tobytes()) == verified[k]["base"]
            for row in rows:
                row[0] = ""
            remote = worst(apply(rows, -base, d)["distant"]).astype("<i4")
            assert sha(remote.tobytes()) == verified[k]["remote"]
            yield k, rows, order, d, {"registered": base, "distant": remote}
    assert not depths


def score(lab, wave, source, reports):
    assert wave in [*WAVES[:-1], "twentieth"]
    recent = wave == "twentieth"
    inventory = (keyed(RESULTS / wave / "source-content.csv") if recent else
                 {r["issue"]: r for r in read(SRC / "inventory.csv") if r["wave"] == wave})
    pins = keyed(Path("results") / f"{wave}-census.csv")
    keys = sorted(inventory)
    logs = dict(zip(keys, (a[0] for a in observe([reports[k] for k in keys])), strict=True))
    counts = keyed(Path("results") / f"{wave}-pairs.csv")
    reference = keyed(RECENT / "receipts.csv") if recent else {}
    output, receipts = {}, []
    stream = replay(inventory) if recent else history(lab, wave, inventory)
    for k, rows, order, d, orders in stream:
        assert len(logs[k]) == int(counts[k]["logs"])
        pin = pins[k]
        assert pin["java_manifest_sha256"] == inventory[k]["manifest"]
        assert pin["parent"] == counts[k]["parent"]
        files = source(pin)
        assert len(files) == int(pin["regular_java"])
        for r in rows:
            r[0] = ""
        values, mask, credit, pairs, missing = combine(rows, files, logs.pop(k), orders["registered"], d)
        if recent:
            assert int(mask.sum()) == int(reference[k]["promoted"])
        del files
        for arm, v in values.items():
            pos = worst(v).astype("<i4")
            assert np.array_equal(pos, independent_worst(v))
            orders[arm] = pos
        assert tuple(orders) == MODELS and all(len(v) == len(rows) for v in orders.values())
        receipts.append(dict(issue=k, wave=wave, repo=pin["repo"], manifest=pin["java_manifest_sha256"],
                             files=pin["regular_java"], pool=len(rows), order=order, invalid=missing,
                             typed=mask.sum(), witnesses=pairs.sum(), writers=(credit > 0).sum(),
                             support=sha(credit.astype("<i8").tobytes()),
                             **{a: sha(v.astype("<i4").tobytes()) for a, v in orders.items()}))
        output[k] = (orders, mask, credit, pairs, d)
        print(k, len(rows), int(mask.sum()), int(pairs.sum()), missing, flush=True)
    assert not logs and output.keys() == inventory.keys()
    return receipts, output


def evaluate(wave, output):
    recent = wave == "twentieth"
    src = RECENT if recent else HISTORY
    old = keyed(src / "paired.csv")
    gold = defaultdict(dict)
    for r in read(src / "edits.csv"):
        k, i = r["issue"], int(r["id"]) - 1
        assert i not in gold[k] and i >= 0
        gold[k][i] = r
    refs = MODELS[:2] if recent else ("base", "remote")
    paired, edits = [], []
    for k, (orders, mask, credit, pairs, d) in output.items():
        prev = old[k]
        if recent:
            group = "difficult" if int(prev["primary_difficult"]) else "other"
            separate = int(prev["separate"])
        else:
            group = prev["group"]
            separate = int(prev["overlap"] == "disjoint")
        best = {a: min((int(v[i]) for i in gold[k]), default=0) for a, v in orders.items()}
        assert all(best[a] == int(prev[b]) for a, b in zip(MODELS[:2], refs, strict=True))
        paired.append(dict(issue=k, repo=prev["repo"], group=group, separate=separate, labels=len(gold[k]),
                           typed=sum(int(mask[i]) for i in gold[k]), writers=sum(int(credit[i] > 0) for i in gold[k]),
                           **best))
        for i, orig in sorted(gold[k].items()):
            assert all(orders[a][i] == int(orig[b]) for a, b in zip(MODELS[:2], refs, strict=True))
            edits.append(dict(issue=k, id=i+1, typed=int(mask[i]), credit=credit[i], witnesses=pairs[i],
                              receiver=d[1, i] if i < d.shape[1] else -1,
                              **{a: v[i] for a, v in orders.items()}))
    return paired, edits


def save(name, table, verify):
    path = DEST / (name + ".csv")
    if verify:
        assert read(path) == [{k: str(v) for k, v in r.items()} for r in table]
    else:
        assert not path.exists(), path
        write(path, table)


def summarize(waves):
    records = []
    for wave in waves:
        records.extend(read(DEST / (wave + "-paired.csv")))
    assert len(records) == len({r["issue"] for r in records}) == (39 if len(waves) == 1 else 228)
    groups = {"all": records, "separate": [r for r in records if int(r["separate"])],
              "difficult": [r for r in records if r["group"] in ("difficult", "distant", "unreached")]}
    groups["separate_difficult"] = [r for r in groups["difficult"] if int(r["separate"])]
    if len(waves) > 1:
        for name in ("near", "distant", "unreached"):
            groups[name] = [r for r in records if r["group"] == name]
    for name, part in groups.items():
        for arm in MODELS:
            ok = np.array([0 < int(r[arm]) <= 10 for r in part])
            ref = np.array([0 < int(r["registered"]) <= 10 for r in part])
            yield {"group": name, "model": arm, "n": len(part), "projects": len({r["repo"] for r in part}),
                       "top10": ok.sum(), "gains": (ok & ~ref).sum(), "losses": (~ok & ref).sum()}


def main():
    assert __debug__ and sys.argv[3:] in ([], ["--verify"])
    verify = len(sys.argv) == 4
    if sys.argv[2] == "summary":
        for tag, waves in (("historical", WAVES[:-1]), ("recent", ["twentieth"])):
            save(tag + "-summary", list(summarize(waves)), verify)
        return
    from atlas.ninth import descriptions, wave
    from atlas.ninth_graph import sources

    assert os.environ["GIT_NO_LAZY_FETCH"] == os.environ["GIT_NO_REPLACE_OBJECTS"] == "1"
    receipts, output = score(Path(sys.argv[2]), wave, sources, descriptions())
    save(wave + "-receipts", receipts, verify)
    paired, edits = evaluate(wave, output)
    save(wave + "-paired", paired, verify)
    save(wave + "-edits", edits, verify)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
