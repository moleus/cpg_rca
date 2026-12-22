"""Separate pre-existing log and stack roots for the EAGLE-471 field diagnostic."""
import json
from hashlib import sha256

from whole.origins51 import OUT, PANEL, engine, inspect, read, save


def replay():
    issue = "EAGLE-471"
    assert engine.wave == "seventeenth"
    case = engine.by_key(engine.wave + "-census")[issue]
    snap, = [r for r in read(PANEL / "graphs.csv")
             if r["view"] == "all" and r["issue"] == issue]
    assert snap["parent"] == case["parent"] and snap["manifest"] == case["java_manifest_sha256"]
    seeds = engine.observations(issue, "all")
    assert sha256(json.dumps(seeds, sort_keys=True).encode()).hexdigest() == snap["roots_sha256"]
    pools = {r["factory"] for r in read(OUT / "jdk.csv")
             if r["runtime"] == r["error"] == "java.util.concurrent.ThreadPoolExecutor"}
    files = engine.sources(case)
    predicate = engine.production_for(engine.wave, engine.prod)
    rows = read(OUT / "chains.csv")
    keys = ("call", "write", "field", "read")
    depths = tuple(k + "_depth" for k in keys)
    index = {tuple(int(r[k]) for k in keys): r for r in rows}
    assert len(index) == len(rows)
    out, distances = [], {}
    for mode, drop in (("logs", ("stack", "lines")), ("frames", ("anchors",))):
        obs = {k: [] if k in drop else v for k, v in seeds.items()}
        stats, chains = inspect(files, obs, predicate, pools, 4096)
        for k in ("digest", "parsed", "nodes", "edges", "methods", "boundMethods", "sourceInvocations"):
            assert str(stats[k]) == snap[k]
        seen = {}
        for r in chains:
            key = tuple(r[k] for k in keys)
            assert key not in seen
            seen[key] = [r[k] for k in depths]
            ref = index[key]
            assert all(str(v) == ref[k] for k, v in r.items() if k not in depths)
        assert seen.keys() == index.keys()
        distances[mode] = seen
        for key in sorted(index):
            out.append(dict(issue=issue, channel=mode, graph=stats["digest"],
                            logKeys=len(obs["anchors"]), stackKeys=len(obs["stack"]),
                            logCalls=stats["logs"], frameCalls=stats["frameCalls"],
                            reachedNodes=stats["origin_seen"], **dict(zip(keys, key)),
                            **dict(zip(depths, seen[key]))))
    for key, ref in index.items():
        for j, k in enumerate(depths):
            d = [v[key][j] for v in distances.values()]
            assert min((x for x in d if x >= 0), default=-1) == int(ref[k])
    save(OUT / "channels.csv", out)


if __name__ == "__main__":
    assert __debug__
    replay()
