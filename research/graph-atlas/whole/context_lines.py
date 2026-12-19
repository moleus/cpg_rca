"""Call the original matcher on selected lines. Emit counts and ranks only."""

import gzip
import json
import os
import sys
from pathlib import Path

from capture import observed
from inference import save


def measure(lines, flags, predict):
    assert lines and len(lines) == len(flags)
    ranked = [predict((line,)) for line in lines]
    hits = [int(0 < rank <= 10) for rank in ranked]
    err = [i for i, f in enumerate(flags) if f]
    first = err[0] if err else None
    d = {
        "n": len(lines),
        "errors": len(err),
        "first": ranked[0],
        "last": ranked[-1],
        "single_hits": sum(hits),
        "error_hits": sum(hits[i] for i in err),
        "all": predict(tuple(lines)),
        "only_errors": predict(tuple(lines[i] for i in err)),
        "error_pos": 0 if first is None else first + 1,
        "error": 0 if first is None else ranked[first],
        "left": 0,
        "right": 0,
        "three": 0,
        "first_three": 0,
        "last_three": 0,
        "triple_hits": 0,
    }
    if first is not None and 0 < first < len(lines) - 1:
        d["left"] = predict(tuple(lines[first - 1 : first + 1]))
        d["right"] = predict(tuple(lines[first : first + 2]))
        d["three"] = predict(tuple(lines[first - 1 : first + 2]))
        triples = [predict(tuple(lines[j : j + 3])) for j in range(len(lines) - 2)]
        assert d["three"] == triples[first - 1]
        d["first_three"], d["last_three"] = triples[0], triples[-1]
        d["triple_hits"] = sum(0 < position <= 10 for position in triples)
    return d


def extract(repo, output):
    from atlas.diagnose import anchors
    from atlas.fresh import build
    from atlas.ninth import descriptions, pairs
    from atlas.typed import base, root, sg, tree

    raw = descriptions()
    os.chdir(base)
    graph = sg.Net(repo)
    graph.state_cache = {}
    rows = []
    for k, row in pairs.items():
        if row["repo"] != repo:
            continue
        info, options = observed(raw[k], build)
        lines = options["template"]
        flags = [build.LEVEL.search(s).group() in {"ERROR", "FATAL"} for s in lines]
        assert [s for s, f in zip(lines, flags, strict=True) if f] == options["error"]
        graph.update(tree(row["parent"]))
        saved = json.loads(
            gzip.decompress((root / "remote" / repo / (k + ".gz")).read_bytes())
        )
        gold = set(saved["gold"])
        base_order = anchors(graph, lines, None)
        assert base_order == saved["all_logs"], k
        cache = {(): [], tuple(lines): base_order}

        def rank(sample, cache=cache, gold=gold):
            if sample not in cache:
                cache[sample] = anchors(graph, sample, None)
            return next((i for i, v in enumerate(cache[sample], 1) if v in gold), 0)

        data = measure(lines, flags, rank)
        assert data["n"] == int(row["logs"]) and data["errors"] == info["errors"]
        pos = data["error_pos"]
        data["center_timed"] = int(
            1 < pos < len(lines)
            and all(build.CLOCK.search(s[:180]) for s in lines[pos - 2 : pos + 1])
        )
        rows.append({"issue": k, "repo": repo, **data})
    assert rows
    save(output, rows)
    print(repo, len(rows), sum(r["n"] for r in rows), flush=True)


if __name__ == "__main__":
    extract(sys.argv[2], Path(sys.argv[3]).resolve())
