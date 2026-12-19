"""Requery Java sources with the same held-out model and tag counterfactuals.
Only ranks and reachability are persisted, no individual terms.
"""

from common_a import AD, HARD, CACHE, TEMP, read, indexed, by, jsondata, write
from cv import fast, masks, select
from header_model import TAIL, FEATURES
from model import positive, flags, hitrank
from prepare import source, signals, THROW, TEXT, TMP
from risk import diff, hit
import re, json, gzip, sys, tempfile, subprocess
from pathlib import Path
import numpy as np
import importlib.util

spec = importlib.util.spec_from_file_location("hard_extract", HARD / "extract.py")
extract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(extract)

names = "base duplicate actual types body first last caused digits ascii donor simple".split()


def submissions(meta):
    dataset = {}
    for item, link, desc in source(TMP):
        k = item["issue"]
        if k not in meta:
            continue
        obs = signals(desc)[1]
        logs = obs["selected"]
        selected = []
        for line in obs["plus_throw"][len(logs) :]:
            start = line.lstrip(" \t>]*#|[{")
            if re.match(
                r"""(?:Caused by:|Suppressed:|Exception in thread\s+["'])""", start
            ) or (
                THROW.match(start) and not re.match(r"Exception\s+(?!in thread)", start)
            ):
                selected.append(line)
        if selected:
            dataset[k] = (" ".join(logs), selected)
    counts = indexed(read(HARD / "intake_counts.csv"))
    assert all(
        len(dataset.get(k, ("", []))[1]) == int(counts[k]["headers"]) for k in meta
    )
    return dataset


def queries(group, data):
    lengths = {k: len(TEXT.findall(" ".join(data[k][1]))) for k in group}
    donor = {}
    out = {}
    for k in group:
        log, lines = data[k]
        other = min(
            (j for j in group if j != k),
            key=lambda j: (abs(lengths[k] - lengths[j]), j),
        )
        donor[k] = other
        raw = " ".join(lines)
        types = THROW.findall(raw)
        fragments = [
            "",
            "",
            raw,
            " ".join(types),
            THROW.sub(" ", raw),
            lines[0],
            lines[-1],
            " ".join(l for l in lines if "Caused by:" in l),
            re.sub(r"\d{3,}", " ", raw),
            re.sub(r"[^\x00-\x7f]", " ", raw),
            " ".join(data[other][1]),
            " ".join(x.split(".")[-1] for x in types),
        ]
        out[k] = [" ".join(TEXT.findall(log + " " + s)) for s in fragments]
        assert out[k][2] == out[k][8] == out[k][9]
    return out, donor


def replay(repo, group, dataset, meta, answers, inputs, binary):
    out = []
    views, donor = queries(group, dataset)
    spec = json.loads(
        gzip.decompress((AD / "forests" / (repo + ".json.gz")).read_bytes())
    )["models"]["headers"]
    with tempfile.TemporaryDirectory(dir=CACHE) as folder:
        d = Path(folder)
        (d / "input.json").write_text(json.dumps({k: inputs[k] for k in group}))
        (d / "intake.json").write_text(json.dumps(views))
        extract.TEMP, extract.INTAKE, extract.BINARY = d, True, binary
        extract.run(repo, set(group))
        with gzip.open(d / (repo + ".intake.gz")) as f:
            for h in f:
                _, key, *v = h.decode().split()
                x = np.fromstring(
                    b"".join(next(f) for i in range(int(v[-1]))),
                    sep=" ",
                    dtype=np.int32,
                ).reshape(-1, 26 + len(TAIL))
                x[:, 2:14][x[:, 2:14] > 150] = 0
                m = np.zeros((len(x), len(FEATURES)), dtype=np.int32)
                m[:, :2] = x[:, :2]
                m[:, -len(TAIL) :] = x[:, 26:]
                gold = flags(m, positive(answers[key]))
                rec = dict(
                    issue=key, repo=repo, donor_issue=donor[key], n=len(dataset[key][1])
                )
                for tag, idx in zip(names, range(12), strict=True):
                    for col, a in [("logs", 0), ("add_headers", idx)]:
                        m[:, FEATURES.index(col)] = x[:, 2 + a]
                        m[:, FEATURES.index("score_" + col)] = x[:, 14 + a]
                    keep = masks(m)["headers"]
                    score = fast.score(spec["artifact"], select(m, spec["panel"]))
                    rec[tag] = hitrank(score * keep, gold)
                    rec["can_" + tag] = int((gold & keep).any())
                assert (
                    rec["base"] == rec["duplicate"]
                    and rec["actual"] == rec["ascii"] == rec["digits"]
                )
                assert int(meta[key]["headers"]) == rec["actual"], (
                    key,
                    meta[key]["headers"],
                    rec["actual"],
                )
                out.append(rec)
    return out


def rebuild():
    meta = indexed(read("casebook.csv"))
    inputs = json.loads((TEMP / "input.json").read_bytes())
    answers = indexed(jsondata("answers"))
    data = submissions(meta)
    print("inputs", len(data), flush=True)
    binary = CACHE / "header_run"
    subprocess.run(
        [
            "g++",
            "-DINTAKE",
            "-std=c++17",
            "-O3",
            str(HARD / "probe.cpp"),
            "-o",
            str(binary),
        ],
        check=True,
    )
    records = {}
    for repo, g in sorted(by([meta[k] for k in data], "repo").items()):
        path = CACHE / ("header_v2_" + repo + ".json")
        if not (path.exists() and "--resume" in sys.argv):
            recs = replay(
                repo, sorted(r["issue"] for r in g), data, meta, answers, inputs, binary
            )
            path.write_text(json.dumps(recs))
        records.update(indexed(json.loads(path.read_bytes())))
        print(repo, len(records), flush=True)
    assert set(records) == set(data)
    for k, r in meta.items():
        if k in records:
            continue
        rec = dict(issue=k, repo=r["repo"], donor_issue="", n=0)
        for tag in names:
            rec.update({tag: r["headers"], "can_" + tag: r["can_headers"]})
        records[k] = rec
    write("header_rows.csv", [records[k] for k in sorted(records)])


def report():
    meta = indexed(read("casebook.csv"))
    rows = read("header_rows.csv")
    totals = []
    for group, req in [
        ("all", lambda r: True),
        ("clean", lambda r: int(r["hard_clean"])),
        ("strict", lambda r: int(r["strict_clean"])),
        ("high_clean", lambda r: int(r["hard_clean"]) and int(r["high"])),
        ("stable_clean", lambda r: int(r["hard_clean"]) and int(r["unmodified"])),
    ]:
        for mask in ["any", "observed"]:
            rr = [
                r
                for r in rows
                if req(meta[r["issue"]]) and (mask == "any" or int(r["n"]))
            ]
            repo = np.array([r["repo"] for r in rr])
            for old in ["base", "actual"]:
                for key in names:
                    v = np.array([hit(r, key) for r in rr])
                    u = np.array([hit(r, old) for r in rr])
                    totals.append(
                        dict(
                            group=group,
                            mask=mask,
                            base=old,
                            m=key,
                            first=u.sum(),
                            hits=v.sum(),
                            covered=sum(int(r["can_" + key]) for r in rr),
                            **diff(v - u, repo),
                        )
                    )
    write("header_test.csv", totals)


if __name__ == "__main__":
    if "--build" in sys.argv:
        rebuild()
    report()
