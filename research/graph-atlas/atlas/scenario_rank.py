import sys, json, gzip, zipfile
import numpy as np
from threadpoolctl import threadpool_limits
from .data import root
from .report import by_key, save, hit
from .carrier_rank import prior, final, prepare, release
from .rerank import assemble, train, pack
from .value_rank import archive
from .transfer import rank

groups = prior + final
test = ["engines", "tooling"]
stages = {"early": 1, "late": 3, "fourth": 5, "fifth": 7, "sixth": 9, "test": 11}
methods = "light selective direct alone ordered reverse shared broad gentle upstream asserted decreasing inverted linked".split()


def weights(v):
    direct = v[:, 0] + 0.3 * v[:, 1] + 0.1 * np.log1p(v[:, 2])
    weak = 0.35 * v[:, 7] + 0.14 * v[:, 8]
    forward = v[:, 3] + v[:, 5]
    reverse = v[:, 4] + v[:, 6]
    return direct, weak, forward, reverse


def options(light, selective, v, flow):
    direct, weak, forward, reverse = weights(v)
    natural = direct + weak
    simple = light + 0.07 * direct
    upstream = (
        flow[:, 0]
        + 0.35 * flow[:, 1]
        + 0.15 * flow[:, 2]
        + 0.35 * flow[:, 3]
        + 0.45 * flow[:, 4]
        + 0.2 * flow[:, 8]
    )
    checked = flow[:, 5]
    return dict(
        upstream=simple + 0.075 * upstream,
        asserted=simple + 0.17 * checked,
        decreasing=simple + 0.35 * flow[:, 6],
        inverted=simple + 0.35 * flow[:, 7],
        linked=simple + 0.035 * upstream + 0.08 * checked + 0.35 * flow[:, 6],
        light=light,
        selective=selective,
        direct=light + 0.07 * direct,
        alone=natural + forward,
        ordered=light + 0.07 * (natural + forward),
        reverse=light + 0.07 * (natural + reverse),
        shared=light + 0.07 * natural,
        broad=light + 0.15 * (natural + forward),
        gentle=light + 0.03 * (natural + forward),
    )


def load(rows):
    for meta, *_ in rows:
        path = "scenarios/" + meta["repo"] + "/" + meta["issue"] + ".gz"
        raw = (root / path).read_bytes()
        s = json.loads(gzip.decompress(raw))
        assert set(s) == {"issue", "tests", "matched", "values", "added", "proof"}
        assert s["issue"] == meta["issue"] and s["values"].keys() == s["proof"].keys()
        assert len(s["added"]) <= 240 and all(
            len(v) == 10 for v in s["values"].values()
        )
        yield path, raw, s


def slice_data(meta):
    path = "slices/" + meta["repo"] + "/" + meta["issue"] + ".gz"
    raw = (root / path).read_bytes()
    item = json.loads(gzip.decompress(raw))
    assert item["issue"] == meta["issue"] and item.keys() == {
        "values",
        "proof",
        "diagnostics",
        "logs",
        "frames",
        "dropped",
        "issue",
    }
    assert item["values"].keys() == item["proof"].keys()
    assert all(len(v) == 9 for v in item["values"].values())
    return path, raw, item


def evaluate(model, row, check, capture=False):
    r, names, y, previous = prepare(model, row, check)
    _, _, s = next(load([row]))
    path = r["repo"] + "/" + r["issue"] + ".gz"
    gold = set(
        json.loads(gzip.decompress((root / "remote" / path).read_bytes()))["gold"]
    )
    more = s["added"]
    full = names + more
    assert len(full) == len(set(full)) and set(s["values"]) <= set(full)
    labels = np.array([k in gold for k in full], dtype=bool)
    np.testing.assert_array_equal(y, labels[: len(names)])
    v = np.array(
        [s["values"].get(k, [0] * 10) for k in full], dtype=np.float32
    ).reshape(-1, 10)
    r.update(
        tests=s["tests"],
        matched=s["matched"],
        old_pool=len(names),
        old_targets=int(y.sum()),
        pool=len(full),
        retrieved=int(labels.sum()),
        added=len(more),
    )
    for j, key in [
        (0, "call"),
        (1, "typed"),
        (3, "before_root"),
        (4, "after_root"),
        (5, "write_read"),
        (6, "read_write"),
        (7, "child"),
        (8, "class"),
    ]:
        mask = v[:, j] > 0
        r["test_" + key] = int(mask.sum())
        r["test_" + key + "_gold"] = int((mask & labels).sum())
    r["test_any_gold"] = int(np.sum(labels & (v > 0).any(axis=1)))

    def pad(name):
        return np.pad(previous[name], (0, len(more)))

    _, _, observed = slice_data(r)
    assert observed["values"].keys() <= set(full)
    flow = np.array(
        [observed["values"].get(k, [0] * 9) for k in full], dtype=np.float32
    ).reshape(-1, 9)
    r["omitted"] = len(observed["dropped"])
    r["seed_count"] = observed["logs"] + observed["frames"]
    for j, key in enumerate(
        "path computes logger guard writer checked consistent opposed cross".split()
    ):
        mask = flow[:, j] > 0
        r["flow_" + key] = int(mask.sum())
        r["flow_" + key + "_gold"] = int((mask & labels).sum())
    scores = options(pad("light"), pad("selective"), v, flow)
    for name, value in scores.items():
        r[name] = rank(value, labels)
        if name in (
            "ordered",
            "linked",
            "light",
            "direct",
            "asserted",
            "decreasing",
            "upstream",
        ):
            r[name + "_top"] = json.dumps(
                [full[j] for j in np.argsort(-value, kind="stable")[:10]],
                separators=(",", ":"),
            )
    assert (
        r["light"] == rank(previous["light"], y)
        or not y.any()
        or previous["light"][y].max() == 0
    )
    if capture:
        return r, full, labels, scores
    return r


def run(phase):
    n = stages[phase]
    known = by_key("through-six")
    frames = by_key("raw-frames")

    def history(waves):
        return [
            r
            for w in waves
            for r in assemble(w)
            if r[0]["issue"] in known
            or (
                w == "study"
                and r[0]["strict"]
                and not int(frames[r[0]["issue"]]["frame_method"])
            )
        ]

    training = history(groups[:n])
    if phase == "test":
        testing = [r for w in test for r in assemble(w)]
        check = by_key("seventh-overlap")
        archive("seventh", testing)
        pack("seventh", testing)
        release("seventh", testing)
    else:
        testing = history(groups[n : n + 2])
        check = {}
    assert not {r[0]["repo"] for r in training} & {r[0]["repo"] for r in testing}
    print(phase, len(training), len(testing), flush=True)
    if phase in ("test", "sixth"):
        tag = "test" if phase == "test" else "training"
        with zipfile.ZipFile("slices-" + tag + ".zip", "w") as out:
            for meta, *_ in testing if phase == "test" else training + testing:
                path, raw, item = slice_data(meta)
                out.writestr(zipfile.ZipInfo(path), raw)
        with zipfile.ZipFile("scenarios-" + tag + ".zip", "w") as out:
            for path, raw, s in load(
                testing if phase == "test" else training + testing
            ):
                out.writestr(zipfile.ZipInfo(path), raw)
    fitted = train(training)
    rows = [evaluate(fitted, r, check) for r in testing]
    save("scenarios-" + phase, rows)
    chosen = [r for r in rows if r["strict6"] and r["clean"]]
    if phase != "test":
        reference = by_key("carriers-" + ("test" if phase == "sixth" else phase))
        assert all(
            hit(r, "light") == hit(reference[r["issue"]], "light") for r in chosen
        )
    print(
        len(chosen),
        sum(bool(r["old_targets"]) for r in chosen),
        sum(bool(r["retrieved"]) for r in chosen),
        {m: sum(hit(r, m) for r in chosen) for m in methods},
        flush=True,
    )
    for r in chosen:
        if hit(r, "ordered") != hit(r, "light"):
            print(r["issue"], r["light"], r["ordered"])


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run(sys.argv[2])
