"""Reconstruct all eight scores without importing the training or ranking code.

Historical mode checks the 79 known reports. Seal mode reads only the inputs,
policy and unlabelled receipts. Evaluate mode additionally compares labels,
full ranks, top blocks and reachability after the prediction checkpoint.
"""

import argparse
import csv
import gzip
import hashlib
import itertools
import json
import lzma
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

BASE = Path(__file__).resolve().parent / "results"
REG = BASE / "transfer"
ORDER = (
    "supplied",
    "initialized",
    "flow",
    "mass",
    "boundary",
    "body_mass",
    "body_boundary",
    "fusion",
)
LOCK = "1cd0afaa2bb0cddff9a19f74c27ec7eed6595a5b9c2fb36d4e1844230f7d9ef6"
CHANNELS = ("logs", "headers", "frames", "point", "mutation")
FIELDS = [
    "role",
    "values",
    "receiver",
    "deep_values",
    "deep_receiver",
    "raw_exact",
    "raw_methods",
    "store",
    "supply",
    "literal",
]


def read(path, delimiter=","):
    with path.open() as f:
        return list(csv.DictReader(f, delimiter=delimiter))


def keyed(path, *fields, delimiter=","):
    rows = read(path, delimiter)
    index = {tuple(r[f] for f in fields) if fields else r["issue"]: r for r in rows}
    assert len(index) == len(rows)
    return index


def sha(b):
    return hashlib.sha256(b).hexdigest()


def write(path, rows):
    if not path.exists():
        with path.open("x", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    assert read(path) == [{k: str(v) for k, v in r.items()} for r in rows]


def worst(scores):
    # Count the size of every distinct block, then cumulate from high to low.
    _, inv, counts = np.unique(-scores, return_inverse=True, return_counts=True)
    return counts.cumsum()[inv]


def words(name):
    parts = re.findall(r"[A-Z]+(?=[A-Z][a-z]|\d|$)|[A-Z]?[a-z]+|[A-Z]+", name)
    return {p.lower() for p in parts if len(p) >= 3}


def specific(terms, active):
    roots = set().union(*(s for s, flag in zip(terms, active, strict=True) if flag))
    counts = Counter(t for group in terms for t in group)
    values = {k: 1.0 / np.sqrt(counts[k]) for k in roots}
    return [max((values.get(t, 0.0) for t in group), default=0.0) for group in terms]


def design(rows, text):
    prior = np.array([float(r[4] or 0) for r in rows])
    pos = worst(prior)
    prod = np.array([r[3] == "1" for r in rows])
    old = np.array([r[5:15] for r in rows], int).T
    role, val, rec, dval, drec, exact, raw, store, supply, lit = np.array(
        [r[15:] for r in rows], int
    ).T
    roots = role != 0
    reached = rec > 0
    writers = (store != 0) & ~roots
    passed = (supply != 0) & ~roots
    files, methods, spans, ctors = [], [], [], []
    for row in rows:
        path, tail = row[2].rsplit(":", 1)
        extent, name = tail.split(" ", 1)
        a, b = map(int, extent.split("-"))
        files.append(path)
        methods.append(words(name))
        spans.append(max(b - a + 1, 1))
        ctors.append(Path(path).stem == name)
    paths, file_ids = np.unique(files, return_inverse=True)

    def tally(x):
        return np.bincount(file_ids, weights=x)[file_ids]

    def peak(x):
        peaks = np.zeros(len(paths))
        np.maximum.at(peaks, file_ids, x)
        return peaks[file_ids]

    file_roots = np.bincount(file_ids, weights=roots) > 0
    size = np.bincount(file_ids)[file_ids]

    def verbs(s):
        return [bool(m.intersection(s.split())) for m in methods]

    def scaled(mask):
        return mask / np.sqrt(max(1, np.count_nonzero(mask)))

    common = {
        "prior_score": prior,
        "prior_rank": -np.log1p(pos / 10),
        "production": prod,
        "retrieved": [r[4] != "" for r in rows],
    }
    graph = dict(
        **common,
        relative=prior / max(1e-10, prior.max()),
        span=np.log(spans),
        ctor=ctors,
        change=verbs("set put write add remove update save"),
        make=verbs("init create build load read parse open"),
        handler=verbs("run handle process execute call"),
        methods=np.log(size),
        file_best=peak(prior),
        file_votes=np.log1p(tally(pos <= 20)),
        prior_root=old[0] != 0,
        log_root=role & 1,
        frame_root=(role & 2) != 0,
        root_file=file_roots[file_ids],
        method_terms=specific(methods, roots),
        file_terms=np.array(specific([words(Path(p).stem) for p in paths], file_roots))[
            file_ids
        ],
        value=val > 0,
        receiver=reached,
        unbounded_value=dval > 0,
        unbounded_receiver=drec > 0,
        exact=exact > 0,
        frames=raw > 0,
        short=reached / np.where(reached, rec + 2, 1),
        rare=scaled(reached),
        only_full=reached & (old[2] <= 0),
        connected_file=np.log1p(tally(reached)),
        connected_share=tally(reached) / size,
        nearest_in_file=peak((drec > 0) / np.where(drec > 0, drec + 2, 1)),
        writer=writers,
        supplier=passed,
        constant=(lit > 0) & ~roots,
        rare_writer=scaled(writers),
        rare_supplier=scaled(passed),
        writer_file=np.log1p(tally(writers)),
        off_stack_writer=writers & ~file_roots[file_ids],
        new_writer=writers & (old[7] == 0),
    )
    body = dict(**common, off_root=~roots)
    for channel, v in zip(CHANNELS, text.T, strict=True):
        body[channel + "_strength"] = np.log1p(v)
        body[channel + "_share"] = v / max(v.max(), 1e-10)
        body[channel + "_producer"] = (prod & ~roots & (v > 0)) / (1 + worst(v) / 10)
    return graph, body, prior, prior + 0.25 * (prod & passed)


def load_weights(historical):
    policy = (REG / "policy.json").read_bytes()
    assert sha(policy) == LOCK
    lock = json.loads(policy)
    assert lock["primary"] == "fusion" and lock["development"] == sha(
        (REG / "development.csv").read_bytes()
    )
    for name, digest in lock["weights"].items():
        assert sha((BASE / name).read_bytes()) == digest
    result = {}
    for family in ("body", "any-edit"):
        rows = read(
            BASE / family / ("fourteenth" if historical else "future") / "weights.csv"
        )
        for r in rows:
            arm = ("body_" if family == "body" else "") + r["model"]
            features = result.setdefault(arm, {})
            assert r["feature"] not in features
            features[r["feature"]] = float(r["weight"])
    assert set(result) == set(ORDER[2:-1])
    return result


def reconstruct(rows, text, weights):
    graph, body, prior, bonus = design(rows, text)
    scores = {"initialized": prior, "supplied": bonus}
    for model, w in weights.items():
        cols = body if model.startswith("body_") else graph
        assert cols.keys() == w.keys()
        x = np.column_stack([cols[k] for k in w])
        if cols is graph:
            x = x.astype("<f4").astype("<f8")
        scores[model] = np.dot(x, np.array(list(w.values())))
    scores["fusion"] = sum(
        1 / (worst(scores[k]) + 10) for k in ("supplied", "mass", "body_boundary")
    )
    return scores


def hit(pos):
    return int(0 < int(pos) <= 10)


def compare(stage, cache):
    historical = stage == "historical"
    wave = "fourteenth" if historical else "fifteenth"
    path = BASE / wave
    meta = keyed(path / "eligibility.csv")
    primary = {k for k, r in meta.items() if r["primary"] == "1"}
    assert len(meta) == (466 if historical else 91) and primary
    body = keyed(BASE / "body" / wave / "source.csv")
    assert set(body) == primary and body == keyed(cache / wave / "source.csv")
    census = keyed(BASE.parents[1] / "results" / (wave + "-census.csv"))
    assert set(census) == set(meta)
    weights = load_weights(historical)
    receipts = keyed(
        REG / ("cutoffs.csv" if historical else "predictions.csv"), "issue", "model"
    )
    assert set(receipts) == set(itertools.product(primary, ORDER))
    checking = stage != "seal"
    labels = defaultdict(set)
    if checking:
        audit = keyed(path / "all-audit.csv")
        with gzip.open(path / "targets.tsv.gz", "rt") as f:
            for r in csv.DictReader(f, delimiter="\t"):
                labels[r["issue"]].add(r["method"])
        observed = keyed(REG / ("development.csv" if historical else "cases.csv"))
        assert set(observed) == primary
        leaders = (
            {}
            if historical
            else keyed(REG / "top.tsv", "issue", "model", "id", delimiter="\t")
        )
    bounds = []
    output = []
    checked = pool = 0
    with lzma.open(path / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        assert next(reader) == [
            "issue",
            "id",
            "method",
            "production",
            "prior_score",
        ] + [v + "_" + k for v in ("prior", "all") for k in FIELDS]
        for k, it in itertools.groupby(reader, key=lambda r: r[0]):
            if k not in primary:
                continue
            primary.remove(k)
            rows = list(it)
            order = sha("".join("\t".join(r[:3]) + "\n" for r in rows).encode())
            info = body[k]
            assert order == info["order"] and info["parent"] == census[k]["parent"]
            assert info["manifest"] == census[k]["java_manifest_sha256"]
            assert len(rows) == len({r[1] for r in rows}) == int(info["rows"])
            with np.load(cache / wave / (k + ".npz"), allow_pickle=False) as data:
                assert str(data["digest"]) == order and tuple(data["names"]) == CHANNELS
                arr = data["scores"]
                assert (
                    arr.shape == (len(rows), 5)
                    and sha(arr.tobytes()) == info["signals"]
                )
                scores = reconstruct(rows, arr.astype("<f8"), weights)
            assert set(scores) == set(ORDER)
            pool += len(rows)
            for name in ORDER:
                vec = scores[name]
                assert np.isfinite(vec).all()
                ref = receipts.pop((k, name))
                assert int(ref["pool"]) == len(rows)
                assert order == ref["order" if historical else "candidate_order"]
                assert sha(vec.astype("<f8").tobytes()) == ref["scores"], (
                    k,
                    name,
                    "scores",
                )
                cut = sorted(vec, reverse=True)[9]
                above = int((vec > cut).sum())
                through = int((vec >= cut).sum())
                if historical:
                    assert (
                        int(ref["first"]) == above + 1
                        and int(ref["last"]) == through
                        and float(ref["tenth"]) == cut
                    )
                else:
                    assert (
                        int(ref["ahead"]) == above
                        and int(ref["tied"]) == through - above
                        and float(ref["cutoff"]) == cut
                    )
                checked += 1
            if not checking:
                continue
            result = observed[k]
            ref = audit[k]
            counts = Counter(r[2] for r in rows)
            y = np.array([r[2] in labels[k] and counts[r[2]] == 1 for r in rows])
            assert len(labels[k]) == int(ref["gold"]) == int(result["gold"])
            assert y.sum() == int(ref["mapped"]) == int(result["mapped"])
            assert all(
                ref[t] == result[t]
                for t in ("pool", "issue", "repo", "outside", "unique")
            )
            for name in ORDER:
                vec = scores[name]
                ranks = worst(vec)
                best = int(ranks[y].min()) if y.any() else 0
                assert best == int(result[name]), (k, name, best, result[name])
                if name in ("supplied", "initialized"):
                    assert best == int(ref[name])
                if not historical:
                    cutoff = sorted(vec, reverse=True)[9]
                    for j in np.flatnonzero(vec >= cutoff):
                        t = leaders.pop((k, name, rows[j][1]))
                        assert (
                            float(t["score"]) == vec[j]
                            and int(t["rank"]) == ranks[j]
                            and int(t["target"]) == int(y[j])
                        )
                output.append(
                    {
                        "issue": k,
                        "repo": ref["repo"],
                        "model": name,
                        "prior": int(ref["initialized"]),
                        "rank": best,
                        "gain": max(0, hit(best) - hit(ref["initialized"])),
                        "loss": max(0, hit(ref["initialized"]) - hit(best)),
                    }
                )
            if not historical:
                assert result["registered"] == result["fusion"]
            # Raw reach counts come from the full graph census, never from a clipped list of leaders.
            bounds.append(bound_row(result, ref))
    assert not primary and not receipts
    if checking:
        assert not leaders
    if stage == "evaluation":
        write(REG / "paired.csv", output)
        write(REG / "bounds.csv", bounds)
        write(REG / "summary-check.csv", summarize(bounds))
    print(
        stage,
        "reports",
        len(body),
        "candidates",
        pool,
        "scores",
        checked,
        "target checks",
        len(output),
    )


def bound_row(r, a):
    prior = hit(r["initialized"])
    first = hit(r["fusion"])
    mapped = int(r["mapped"])
    gold = int(r["gold"])
    reached = int(a["receiver_targets"]) > 0
    deep = int(a["deep_receiver_targets"]) > 0
    assert not reached or deep
    return {
        "issue": r["issue"],
        "repo": r["repo"],
        "gold": gold,
        "mapped": mapped,
        "unique": int(r["unique"]),
        "outside_file": int(r["outside"]),
        "prior": prior,
        "hit": first,
        "gain": first * (1 - prior),
        "loss": prior * (1 - first),
        "receiver24": int(reached),
        "unbounded": int(deep),
        "outside_prior_and_reach": int(not prior and not deep),
        "prior_or_receiver24": int(prior or reached),
        "prior_or_unbounded": int(prior or deep),
        "mapped_ceiling": int(mapped > 0),
        "unmapped_possible": int(not first and mapped < gold),
    }


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        for key in ["all", r["repo"], "single" if r["gold"] == 1 else "multiple"]:
            groups[key].append(r)
        for flag in ("unique", "outside_file", "outside_prior_and_reach"):
            if r[flag]:
                groups[flag].append(r)
    result = []
    for group, items in groups.items():
        delta = Counter()
        for r in items:
            delta[r["repo"]] += r["hit"] - r["prior"]
        changes = [d for d in delta.values() if d]
        total = abs(sum(changes))
        p = sum(
            abs(sum(a * b for a, b in zip(s, changes, strict=True))) >= total
            for s in itertools.product((-1, 1), repeat=len(changes))
        ) / (2 ** len(changes))
        vals = {
            k: sum(r[k] for r in items)
            for k in rows[0]
            if k not in ("issue", "repo", "outside_file", "unique")
        }
        result.append(
            dict(
                group=group,
                n=len(items),
                need=(4 * len(items) + 4) // 5,
                **vals,
                p_project=p,
            )
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["historical", "seal", "evaluation"])
    parser.add_argument("cache", type=Path)
    opt = parser.parse_args()
    assert __debug__
    with threadpool_limits(1):
        compare(opt.stage, opt.cache)
