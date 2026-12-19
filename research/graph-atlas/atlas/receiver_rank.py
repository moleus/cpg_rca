import sys, json, gzip, zipfile
import numpy as np
from threadpoolctl import threadpool_limits
from .data import root
from .receiver_features import channels
from .report import by_key, save, hit
from .rerank import assemble, train, pack
from .value_rank import archive
from .carrier_rank import release
from .scenario_rank import groups, test, stages, evaluate, load, slice_data
from .transfer import rank

waves = ["analytics", "applications"]
methods = "upstream ancestry typed all_paths writes early_write surgical offset created initialized mixed_state wide_state".split()


def scores(base, x):
    (
        ancestor,
        typed,
        broad,
        field,
        mutator,
        checked,
        cell,
        cross,
        early,
        writer,
        ctor,
    ) = x.T
    shared = broad + field + 0.25 * cross + 0.5 * mutator
    weight = 0.11 * writer + 0.08 * checked + 0.04 * field + 0.24 * cell
    return dict(
        upstream=base,
        ancestry=base + 0.08 * ancestor,
        typed=base + 0.08 * typed,
        all_paths=base + 0.08 * broad,
        writes=base + 0.12 * field,
        early_write=base + 0.18 * writer,
        surgical=base + weight,
        offset=base + 0.24 * cell,
        created=base + 0.18 * ctor,
        initialized=base + 0.18 * ctor + 0.24 * cell,
        mixed_state=base + 0.04 * shared + weight,
        wide_state=base + 0.15 * shared + weight,
    )


def get(meta):
    path = "receivers/" + meta["repo"] + "/" + meta["issue"] + ".gz"
    raw = (root / path).read_bytes()
    item = json.loads(gzip.decompress(raw))
    assert (
        item["issue"] == meta["issue"] and item["values"].keys() == item["proof"].keys()
    )
    assert all(len(v) == len(channels) for v in item["values"].values())
    assert set(item) == {
        "issue",
        "values",
        "proof",
        "edges",
        "logs",
        "frames",
        "diagnostics",
        "dropped",
        "extra",
    }
    return path, raw, item


def rerank(meta, names, labels, base):
    _, _, data = get(meta)
    assert data["values"].keys() <= set(names)
    x = np.array(
        [data["values"].get(k, [0] * len(channels)) for k in names], dtype=np.float64
    ).reshape(-1, len(channels))
    out = dict(
        **meta,
        extra_files=data["extra"],
        receiver_dropped=len(data["dropped"]),
        receiver_errors=data["diagnostics"],
        receiver_roots=data["logs"] + data["frames"],
    )
    for kind in ("receiver", "unresolvedReceiver", "mutation", "cell"):
        out["edges_" + kind] = int(data["edges"].get(kind, 0))
    for j, key in enumerate(channels):
        found = x[:, j] > 0
        out["path_" + key] = int(found.sum())
        out["path_" + key + "_gold"] = int(np.sum(found & labels))
    variants = scores(base, x)
    assert set(variants) == set(methods)
    for k, v in variants.items():
        out[k] = rank(v, labels)
        if k in (
            "upstream",
            "surgical",
            "mixed_state",
            "offset",
            "wide_state",
            "writes",
            "early_write",
            "initialized",
        ):
            out[k + "_top"] = json.dumps(
                [names[i] for i in np.argsort(-v, kind="stable")[:10]],
                separators=(",", ":"),
            )
    return out


def development():
    out = []
    for k, m in by_key("through-seven").items():
        prev = json.loads(
            gzip.decompress((root / "previous" / (k + ".gz")).read_bytes())
        )
        meta = dict(
            issue=k, repo=m["repo"], phase=prev["phase"], hypothesis=m["hypothesis"]
        )
        row = rerank(
            meta,
            prev["names"],
            np.array(prev["labels"], bool),
            np.array(prev["scores"]),
        )
        out.append({a: v for a, v in row.items() if not a.endswith("_top")})
    with zipfile.ZipFile("receivers-training.zip", "w") as archive_file:
        for r in by_key("through-seven").values():
            path, raw, _ = get(r)
            archive_file.writestr(zipfile.ZipInfo(path), raw)
    save("receivers-development", out)
    summarize(out)


def summarize(rows):
    print(len(rows), {m: sum(hit(r, m) for r in rows) for m in methods})
    print({k: sum(r["path_" + k + "_gold"] > 0 for r in rows) for k in channels})
    for m in methods[1:]:
        print(
            m,
            "+".join(r["issue"] for r in rows if hit(r, m) and not hit(r, "upstream")),
            "lost",
            ",".join(r["issue"] for r in rows if not hit(r, m) and hit(r, "upstream")),
        )


def history():
    frames = by_key("raw-frames")
    known = by_key("through-seven")
    return [
        r
        for w in groups + test
        for r in assemble(w)
        if r[0]["issue"] in known
        or (
            w == "study"
            and r[0]["strict"]
            and not int(frames[r[0]["issue"]]["frame_method"])
        )
    ]


def past():
    rows = history()
    assert len(rows) == 387
    dest = root / "previous"
    dest.mkdir(exist_ok=True)
    training = rows[:74]
    held = by_key("through-seven")
    assert all(r[0]["issue"] not in held for r in training)
    for phase in stages:
        refs = by_key("scenarios-" + phase)
        testing = [r for r in rows[74:] if r[0]["issue"] in refs]
        assert not {r[0]["repo"] for r in training} & {r[0]["repo"] for r in testing}
        print(phase, len(training), len(testing), flush=True)
        fitted = train(training)
        for row in testing:
            rec, names, labels, options = evaluate(fitted, row, {}, True)
            k = rec["issue"]
            assert rec["strict6"] and int(refs[k]["upstream"]) == rec["upstream"]
            data = dict(
                names=names,
                labels=list(map(int, labels)),
                scores=options["upstream"].tolist(),
                phase=phase,
            )
            (dest / (k + ".gz")).write_bytes(
                gzip.compress(json.dumps(data).encode(), mtime=0)
            )
        training += testing
    assert len(training) == 387
    development()


def future():
    training = history()
    testing = [r for w in waves for r in assemble(w)]
    assert len(training) == 387 and len(testing) == 200
    assert not {r[0]["repo"] for r in training} & {r[0]["repo"] for r in testing}
    check = by_key("eighth-overlap")
    archive("eighth", testing)
    pack("eighth", testing)
    release("eighth", testing)
    for kind, reader in (("slices", slice_data), ("receivers", get)):
        with zipfile.ZipFile(kind + "-eighth.zip", "w") as out:
            for meta, *_ in testing:
                path, raw, _ = reader(meta)
                out.writestr(zipfile.ZipInfo(path), raw)
    with zipfile.ZipFile("scenarios-eighth.zip", "w") as out:
        for path, raw, _ in load(testing):
            out.writestr(zipfile.ZipInfo(path), raw)
    fitted = train(training)
    rows = []
    for row in testing:
        rec, names, labels, options = evaluate(fitted, row, check, True)
        result = rerank(rec, names, labels, options["upstream"])
        assert result["upstream"] == rec["upstream"]
        rows.append(result)
    save("receivers-test", rows)
    summarize([r for r in rows if r["strict6"] and r["clean"]])


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        {"past": past, "development": development, "test": future}[sys.argv[2]]()
