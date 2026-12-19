"""Measure the isolated lexical effect of adding attachment lines to the same Jira anchors."""

from common_h import TEMP, LAB, HERE, read, write, indexed, jsondata
from header_model import SETS, FEATURES, TAIL, columns, model, MODELS
from model import flags, positive, hitrank
from fast import score
from intake import VIEWS
import numpy as np
import sys, json, subprocess, gzip
from concurrent.futures import ProcessPoolExecutor
from analysis import pair

CACHE = TEMP / "attached"
OPTIONS = ["original", "combined", "near2"]
SIDES = ["before", "after", "sampled"]


def neighbors(text):
    from evaluate import norm, extract, CACHE as SOURCE
    import random, hashlib

    for v in text.values():
        for key in SIDES:
            v[key] = v["original"][:]
    for r in read(LAB / "quality/attachments/sources.csv"):
        key = r["issue"]
        v = text[key]
        body = (SOURCE / r["id"]).read_bytes()
        assert hashlib.sha256(body).hexdigest() == r["sha256"]
        lines = extract(body)
        seen = {norm(x) for x in v["original"]}
        anchors = {i for i, x in enumerate(lines) if norm(x) in seen}
        before = {j for i in anchors for j in range(max(0, i - 2), i + 1)}
        after = {j for i in anchors for j in range(i, min(i + 3, len(lines)))}
        rng = random.Random("20261219/" + r["id"])
        random_lines = anchors | set(
            rng.sample(
                sorted(set(range(len(lines))) - anchors),
                len(before | after) - len(anchors),
            )
        )
        assert len(random_lines) == len(before | after)
        for tag, picks in zip(SIDES, [before, after, random_lines], strict=True):
            v[tag].extend(lines[j] for j in sorted(picks))
    assert all(len(v["near2"]) == len(v["sampled"]) for v in text.values())


def run_repo(repo):
    import importlib.util

    spec = importlib.util.spec_from_file_location("hard_extract", HERE / "extract.py")
    extract = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(extract)

    extract.TEMP = CACHE
    extract.BINARY = CACHE / "probe"
    extract.INTAKE = True
    extract.run(repo, set(json.loads((CACHE / "intake.json").read_bytes())))


def prepare(sides):
    options = SIDES if sides else OPTIONS
    sys.path.insert(0, str(LAB / "quality/attachments"))
    from evaluate import read_inputs
    from prepare import TEXT

    items, text = read_inputs()
    if sides:
        neighbors(text)
    CACHE.mkdir(exist_ok=True, parents=True)
    parsed = json.loads((TEMP / "intake.json").read_bytes())
    original = json.loads((TEMP / "input.json").read_bytes())
    inputs = {}
    for key, meta in items.items():
        if meta["split"] == "dev":
            continue
        views = []
        rows = text[key]
        for name in options:
            assert rows[name][: len(rows["original"])] == rows["original"]
            logs = rows[name][len(rows["original"]) :]
            extra = " ".join(TEXT.findall(" ".join(logs)))
            views += [
                (parsed[key][VIEWS.index(k)] + " " + extra).strip()
                for k in SETS["header"]
            ]
        assert len(views) == 12
        inputs[key] = views
    assert len(inputs) == 51
    (CACHE / "intake.json").write_text(json.dumps(inputs))
    (CACHE / "input.json").write_text(json.dumps({k: original[k] for k in inputs}))
    repos = sorted(set(items[k]["repo"] for k in inputs))
    subprocess.run(
        [
            "g++",
            "-DINTAKE",
            "-std=c++17",
            "-O3",
            str(HERE / "probe.cpp"),
            "-o",
            str(CACHE / "probe"),
        ],
        check=True,
    )
    with ProcessPoolExecutor(max_workers=2) as pool:
        list(pool.map(run_repo, repos))
    keys = []
    data = []
    starts = [0]
    for repo in repos:
        with gzip.open(CACHE / (repo + ".intake.gz"), "rb") as f:
            for h in f:
                _, key, *v = h.decode().split()
                n = int(v[-1])
                x = np.fromstring(
                    b"".join(next(f) for i in range(n)), sep=" ", dtype=np.int32
                ).reshape(n, 26 + len(TAIL))
                x[:, 2:14][x[:, 2:14] > 150] = 0
                keys.append(key)
                data.append(x)
                starts.append(starts[-1] + n)
    assert set(keys) == set(inputs)
    np.savez_compressed(
        HERE / ("side.npz" if sides else "attached.npz"),
        keys=keys,
        data=np.concatenate(data),
        starts=starts,
    )


def evaluate_group(sides):
    options = SIDES if sides else OPTIONS
    labels = indexed(read("ledger.csv"))
    prev = indexed(read("header_ranks.csv"))
    truth = indexed(jsondata("answers"))
    matches = indexed(read(LAB / "quality/attachments/alignment.csv"))
    meta = indexed(read(LAB / "quality/attachments/ranks.csv"))
    out = []
    with np.load(
        HERE / ("side.npz" if sides else "attached.npz"), allow_pickle=False
    ) as g:
        x = g["data"]
        starts = g["starts"]
        keys = g["keys"].tolist()
    for k, i, j in zip(keys, starts, starts[1:]):
        p = meta[k]
        r = dict(
            issue=k,
            repo=p["repo"],
            cohort=labels[k]["cohort"],
            template_group=labels[k]["template_group"],
            base=int(p["base_lines"]),
            additional=int(p["extracted"]),
            shared=int(p["shared"]),
            aligned=int(matches[k]["clock_and_tail"]),
        )
        for idx, tag in enumerate(options):
            a = x[i:j]
            u = 2 + idx * 4
            f = FEATURES
            m = np.zeros((len(a), len(f)), dtype=np.int32)
            m[:, :2] = a[:, :2]
            m[:, -len(TAIL) :] = a[:, 26:]
            for t, z in enumerate(SETS["header"]):
                m[:, f.index(z)] = a[:, u + t]
                m[:, f.index("score_" + z)] = a[:, u + 12 + t]
            from header_model import subset_mask

            m = m[subset_mask(m, "header")]
            y = flags(m, positive(truth[k]))
            for use in (False, True):
                name = model("header", use)
                spec = json.loads((MODELS / (name + ".json")).read_bytes())
                cols = columns("header", use)
                assert spec["columns"] == cols
                rank = hitrank(
                    score(spec["model"], m[:, [f.index(c) for c in cols]]), y
                )
                if tag == "original":
                    assert rank == int(prev[k][name]), (k, rank, prev[k][name])
                r[tag + ("_calls" if use else "_text")] = rank
            r[tag + "_bm"] = min((v for v in m[y, f.index("logs")] if v), default=0)
            r[tag + "_covered"] = int(y.any())
        if not sides:
            assert r["original_bm"] == int(labels[k]["logs"])
        out.append(r)
    assert len(out) == 51
    return out


def evaluate():
    out = evaluate_group(False)
    extra = indexed(evaluate_group(True))
    for r in out:
        r.update(extra[r["issue"]])
    write("attached.csv", out)
    summary = []
    for group, g in [
        ("transfer", out),
        ("hard", [r for r in out if r["cohort"] == "hard"]),
        ("aligned", [r for r in out if r["aligned"]]),
        ("aligned_hard", [r for r in out if r["aligned"] and r["cohort"] == "hard"]),
    ]:
        for suffix in ["bm", "text", "calls"]:
            for tag in OPTIONS[1:] + SIDES:
                rec = pair(g, "original_" + suffix, tag + "_" + suffix)
                summary.append(dict(group=group, **rec))
                print(
                    group,
                    suffix,
                    tag,
                    rec["n"],
                    rec["a"],
                    rec["b"],
                    rec["wins"],
                    rec["losses"],
                )
            summary.append(
                dict(group=group, **pair(g, "sampled_" + suffix, "near2_" + suffix))
            )
    write("attachment_pairs.csv", summary)


if __name__ == "__main__":
    if "--prepare" in sys.argv:
        prepare(False)
    if "--prepare" in sys.argv or "--sides" in sys.argv:
        prepare(True)
    evaluate()
