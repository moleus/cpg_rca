import csv, json, lzma, zlib
from collections import Counter
from pathlib import Path
from .data import root, source, rows

lab = root / "graph-atlas"
old = root / "lab"


def read(p):
    return json.loads(p.read_bytes())


def records(n):
    with lzma.open(lab / (n + ".jsonl.xz")) as stream:
        for line in stream:
            yield json.loads(line)


def write(name, data):
    with open("results/" + name + ".csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=data[0], lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def run():
    labels = read(lab / "targets.json")
    assert labels == read(old / "targets.json")
    cat = read(lab / "catalog.json")
    order = read(root / "log-order/gold.json")
    fixes = {v["fix"] for v in [*labels.values(), *order.values()]}
    parents = {v["base"] for v in cat.values()} | {
        v["base"] for v in read(root / "log-order/records.json").values()
    }
    overlap = []
    for r in rows(source / "cases.csv"):
        k = r["issue"]
        flags = [
            int(k in labels),
            int(k in order),
            int(r["fix"] in fixes),
            int(r["parent"] in parents),
        ]
        overlap.append(
            dict(
                issue=k,
                repo=r["repository"],
                logs=int(int(r["log_lines"]) > 0),
                atlas=flags[0],
                order=flags[1],
                fix=flags[2],
                parent=flags[3],
            )
        )
        if r["repository"] in ("zookeeper", "flink"):
            assert not any(flags)
    write("overlap", overlap)
    for subset in [overlap, [r for r in overlap if r["logs"]]]:
        print(
            "overlap",
            len(subset),
            {k: sum(r[k] for r in subset) for k in ("atlas", "order", "fix", "parent")},
        )
    pairs = read(old / "pairs.json")
    seq = []
    for k, r in pairs.items():
        d = json.loads(zlib.decompress((old / "facts" / (k + ".z")).read_bytes()))
        a, b = r["a"], r["b"]
        p = d["pairs"][f"{min(a, b)}-{max(a, b)}"]

        def pool(i):
            step = p.get(str(i)) if isinstance(p, dict) else None
            return (
                (set(step["spine"] + step["between"]) - set(cat[k]["matches"]))
                if step
                else set()
            )

        fw, bw = pool(a), pool(b)
        g = set(labels[k]["gold"])
        seq.append(
            dict(
                issue=k,
                forward=len(fw),
                reverse=len(bw),
                bag_hit=int(bool(g & (fw | bw))),
                forward_hit=int(bool(g & fw)),
                lost=int(bool(g & bw) and not g & fw),
                limit=int(p == "limit"),
            )
        )
    write("paths", seq)
    print(
        "paths",
        len(seq),
        Counter(
            {
                f: sum(r[f] for r in seq)
                for f in ("bag_hit", "forward_hit", "lost", "limit")
            }
        ),
    )
    slates = read(old / "slates.json")
    out = []
    expand = dict(records("expand"))
    files = {k: set(v["rows"]) for k, v in records("filedata")}
    for k, d in records("features"):
        g = set(labels[k]["gold"])
        m = d["meta"]
        s = slates[k]
        seeds = set().union(
            *(
                s.get("old_" + n, s[n])
                for n in ("bm25", "matched", "simple", "text", "call", "full")
            )
        )
        pool = set(d["rows"])
        assert seeds <= pool and len(seeds) == m["reserved"]
        extra = set().union(*(set(v) for v in expand[k].values()))
        assert not extra & pool
        gf = {x.split(":")[0] for x in g}
        combined = pool | extra
        out.append(
            dict(
                issue=k,
                project=cat[k]["p"],
                methods=m["realMethods"],
                precap=m["all"],
                reserved=len(seeds),
                saved=len(pool),
                added=len(extra),
                gold=len(g),
                seed_hit=int(bool(g & seeds)),
                saved_hit=int(bool(g & pool)),
                file_hit=int(bool(gf & files[k])),
                expanded_hit=int(bool(g & combined)),
                all_hit=int(g <= combined),
                recovered=len(g & combined),
                truncated=int(m["all"] > len(pool)),
            )
        )
    assert len(out) == 1018
    write("coverage", out)
    print("coverage", len(out), {f: sum(r[f] for r in out) for f in list(out[0])[7:]})
    print(
        "file only",
        sum(r["file_hit"] and not r["saved_hit"] for r in out),
        "uncapped misses",
        sum(not r["truncated"] and not r["saved_hit"] for r in out),
    )


if __name__ == "__main__":
    run()
