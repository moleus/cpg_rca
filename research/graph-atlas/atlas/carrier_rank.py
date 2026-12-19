import sys, json, gzip, zipfile, hashlib
import numpy as np
from threadpoolctl import threadpool_limits
from .data import root
from .report import by_key, hit, save
from .rerank import assemble, train, scores, pack
from .value_rank import extend, combine, archive, development
from .transfer import rank

prior = development + ["content", "infra"]
final = ["libraries", "containers"]
tiers = [("early", 1), ("late", 3), ("fourth", 5), ("fifth", 7), ("test", 9)]


def boosts(v):
    strength = (
        0.15 * v[:, 0]
        + 0.12 * v[:, 3]
        + 0.33 * v[:, 4]
        + 0.22 * v[:, 7]
        + 0.10 * v[:, 8]
        + 0.07 * v[:, 11]
        + 0.13 * v[:, 12]
        + 0.35 * v[:, 15]
        + 0.22 * v[:, 16]
    )
    return np.column_stack([strength, v[:, 18], v[:, 17]])


def options(selective, soft, v):
    rel, sink, stream = boosts(v).T
    return dict(
        selective=selective,
        soft=soft,
        only=rel + sink + 0.1 * stream,
        boundary=soft + 0.55 * sink,
        light=soft + 0.035 * rel + 0.55 * sink,
        wide=soft + 0.12 * rel + 0.55 * sink,
        stream=soft + 0.55 * stream,
        retained=selective + 0.55 * sink,
    )


def fingerprint(value):
    return hashlib.sha256(value.encode()).hexdigest()


def read_graph(meta):
    name = "carriers/" + meta["repo"] + "/" + meta["issue"] + ".gz"
    raw = (root / name).read_bytes()
    item = json.loads(gzip.decompress(raw))
    if "stems" in item:
        item["stem_hashes"] = sorted(map(fingerprint, item.pop("stems")))
        raw = gzip.compress(json.dumps(item, separators=(",", ":")).encode(), mtime=0)
    assert item["issue"] == meta["issue"]
    assert item.keys() == {
        "issue",
        "persist",
        "classes",
        "frames",
        "stem_hashes",
        "added",
        "values",
        "proof",
    }
    assert item["values"].keys() == item["proof"].keys()
    assert all(len(v) == 20 and ".java:" in k for k, v in item["values"].items())
    assert len(item["added"]) <= 200
    return name, raw, item


def release(name, rows):
    with zipfile.ZipFile("carriers-" + name + ".zip", "w") as out:
        for meta, *_ in rows:
            path, raw, _ = read_graph(meta)
            out.writestr(zipfile.ZipInfo(path), raw)


def prepare(fitted, row, check):
    meta, keys, x, y, n = extend(row)
    path, _, c = read_graph(meta)
    info = json.loads(
        gzip.decompress((root / path.replace("carriers/", "remote/")).read_bytes())
    )
    gold = set(info["gold"])
    stems = {k.split(":")[0].split("/")[-1][:-5] for k in gold}
    visible = bool(gold & set(c["frames"]))
    held = bool(set(c["stem_hashes"]) & set(map(fingerprint, stems)))
    original = scores(fitted, x[:n, :112])["state"] if n else np.zeros(0)
    base = combine(original, np.zeros(len(y)), x[:, 112:])
    extended = keys + c["added"]
    assert len(extended) == len(set(extended))
    excluded = set(c["frames"])
    assert not excluded & set(c["added"])
    ids = [i for i, k in enumerate(extended) if k not in excluded]
    names = [extended[i] for i in ids]
    labels = np.array([k in gold for k in names], bool)
    v = np.array(
        [c["values"].get(k, [0] * 20) for k in names], dtype=np.float32
    ).reshape(-1, 20)
    assert c["values"].keys() <= set(names)

    def masked(name):
        return np.pad(base[name], (0, len(c["added"])))[ids]

    out = dict(
        **meta,
        clean=int(not any(check[meta["issue"]][z] for z in ("words", "raw", "source")))
        if check
        else 1,
        strict6=int(meta["strict"] and not visible),
        outside=int(not held),
        frame_gold=int(visible),
        persist=c["persist"],
        classes=c["classes"],
        before=int(y.sum()),
        pool=len(names),
        retrieved=int(labels.sum()),
        added=len(c["added"]),
    )
    for col, name in [
        (0, "any_path"),
        (3, "nested"),
        (4, "shared"),
        (8, "retain"),
        (15, "alias"),
        (16, "mutation"),
        (17, "stream_write"),
        (18, "boundary_write"),
    ]:
        mask = v[:, col] > 0
        out[name] = int(mask.sum())
        out[name + "_gold"] = int((mask & labels).sum())
    return out, names, labels, options(masked("selective"), masked("soft"), v)


def evaluate(fitted, row, check):
    out, names, labels, models = prepare(fitted, row, check)
    for method, s in models.items():
        out[method] = rank(s, labels)
        if method in ("light", "boundary", "wide"):
            out[method + "_top"] = json.dumps(
                [names[i] for i in np.argsort(-s, kind="stable")[:10]],
                separators=(",", ":"),
            )
    if out["strict6"]:
        assert out["before"] <= out["retrieved"]
    return out


def run(phase):
    n = dict(tiers)[phase]
    frames = by_key("raw-frames")

    def load(groups):
        return [
            r
            for w in groups
            for r in assemble(w)
            if r[0]["strict"]
            and r[0]["issue"] in frames
            and (w == "study" or int(frames[r[0]["issue"]]["historical"]))
        ]

    prev = load(prior[:n])
    training = [r for r in prev if not int(frames[r[0]["issue"]]["frame_method"])]
    if phase == "test":
        testing = [r for w in final for r in assemble(w)]
        check = by_key("sixth-overlap")
        archive("sixth", testing)
        pack("sixth", testing)
        release("test", testing)
    else:
        testing = load(prior[n : n + 2])
        check = {}
        if phase == "fifth":
            release("training", prev + testing)
    assert not {r[0]["repo"] for r in training} & {r[0]["repo"] for r in testing}
    print(phase, len(training), len(testing), flush=True)
    fitted = train(training)
    rows = [evaluate(fitted, r, check) for r in testing]
    if phase != "test":
        for r in rows:
            z = frames[r["issue"]]
            assert (
                int(z["frame_method"]) == r["frame_gold"]
                and int(z["frame_file"]) != r["outside"]
            )
    save("carriers-" + phase, rows)
    chosen = [r for r in rows if r["strict6"] and r["clean"]]
    print(
        len(chosen),
        sum(bool(r["before"]) for r in chosen),
        sum(bool(r["retrieved"]) for r in chosen),
        {
            m: sum(hit(r, m) for r in chosen)
            for m in "selective soft only boundary light wide stream retained".split()
        },
    )
    for r in chosen:
        if r["boundary_write"] or hit(r, "light") != hit(r, "soft"):
            print(
                *(
                    r[m]
                    for m in "issue selective soft boundary light wide boundary_write boundary_write_gold".split()
                )
            )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run(sys.argv[2])
