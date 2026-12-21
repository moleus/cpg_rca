"""Replay a small set of observed Java failure mechanisms on entire candidate pools."""

import csv
import hashlib
import lzma
import re
import sys
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from whole import choice, transfer
from whole.body_signal import observe, row_hash

ROOT = choice.ROOT
STAMP = re.compile(r"^[{ ]*(\d{4}[-/]\d\d[-/]\d\d \d\d:\d\d:\d\d - .+? - )")
CAST = re.compile(
    r"(?:class )?(?:[\w$]+\.)*([\w$]+) cannot be cast to (?:class )?(?:[\w$]+\.)*([\w$]+)"
)
RANGE = re.compile(r"String index out of range:\s*-\d+\b", re.IGNORECASE)
CHARSET = re.compile(
    r"(?:invalid encoding name|\bunsupportedencodingexception|\bunsupportedcharsetexception)\b",
    re.IGNORECASE,
)
CLASS = re.compile(r"\b(?:[a-z][\w$]*\.){2,}([A-Z]\w+)\b")
BROKEN = re.compile(r"\.(?:<clinit>)?\(([\w$]+)\.java:\d+\)$")
TRIM = re.compile(
    r"\b(\w+)\s*\.\s*substring\s*\(\s*0\s*,\s*\1\s*\.\s*length\s*\(\s*\)\s*-\s*1\s*\)"
)
DEFAULT = re.compile(r'"file\.encoding"|\bdefaultCharset\s*\(')
KINDS = ("negative_end", "charset", "cast", "initialization")


def recover(text, logs):
    accepted = set(logs)
    stamps = {m[1] for line in logs if (m := STAMP.match(line))}
    extra = []
    previous = ""
    for line in text.splitlines():
        if line[:2000] not in accepted:
            m = STAMP.match(line)
            if m and m[1] in stamps:
                tail = line[m.end() :].strip()
                if re.match(
                    r"(?:Caused by:\s*)?(?:[\w$]+\.)+[\w$]*(?:Exception|Error):", tail
                ):
                    extra.append(tail)
            elif (
                previous in accepted
                and previous.endswith(("'", '"'))
                and line.startswith(previous[-1])
            ):
                extra.append(line)
        previous = line
    return extra


def query(lines, frames):
    s = "\n".join(lines)
    signals = {}
    if RANGE.search(s):
        signals["negative_end"] = True
    if CHARSET.search(s):
        signals["charset"] = True
    if pairs := set(CAST.findall(s)):
        signals["cast"] = pairs
    if "ExceptionInInitializerError" in s:
        files = {m[1] for f in frames if (m := BROKEN.search(f))}
        classes = {
            n for n in CLASS.findall(s) if not n.endswith(("Exception", "Error"))
        }
        if files and classes:
            signals["initialization"] = (files, classes)
    return signals


def scores(signals, stem, method, body):
    result = np.zeros(len(KINDS), dtype=np.int16)
    if "negative_end" in signals and TRIM.search(body):
        result[0] = 1
    if "charset" in signals and DEFAULT.search(body):
        result[1] = 1 + int(
            bool(re.search(r"xml|charset|writer|getBytes", body, re.IGNORECASE))
        )
    if "cast" in signals and "instanceof" in body:
        types = set(re.findall(r"\binstanceof\s+(?:[\w$]+\.)*([\w$]+)", body))
        for left, right in signals["cast"]:
            if left in types and right in types:
                result[2] = 1 + int(left == "String" and ".toString(" in body)
    if "initialization" in signals:
        files, classes = signals["initialization"]
        if stem in files and any(method.endswith(t) for t in classes):
            result[3] = 1
    return result


def matrices(rows, files, views):
    out = np.zeros((len(views), len(rows), len(KINDS)), dtype=np.int16)
    if not any(views):
        return out, 0
    source = {
        path: re.split(r"\r\n?|\n", raw.decode("utf8", errors="replace"))
        for path, raw in files.items()
    }
    invalid = 0
    for i, row in enumerate(rows):
        if row[1].startswith("u") or row[3] != "1":
            continue
        path, label = row[2].rsplit(":", 1)
        extent, method = label.split(" ", 1)
        start, end = map(int, extent.split("-"))
        if not 1 <= start <= end <= len(source[path]):
            invalid += 1
            continue
        stem = path.rsplit("/", 1)[-1][:-5]
        body = "\n".join(source[path][start - 1 : end])
        for v, hints in enumerate(views):
            if hints:
                out[v, i] = scores(hints, stem, method, body)
    assert np.all(out[0] <= out[1])
    return out, invalid


def order(base, mat, rows, use_path):
    size = len(base)
    tier = mat.max(axis=1).astype(np.int64)
    if use_path:
        near = np.array([0 < int(r[18]) <= 2 for r in rows])
        tier = tier * 2 + (near & (tier > 0))
    return size * tier - choice.worst(base)


def candidates(wave, items, cache):
    if wave in ("fourteenth", "fifteenth"):
        receipts = (
            ROOT
            / "transfer"
            / ("cutoffs.csv" if wave == "fourteenth" else "predictions.csv")
        )
        index = {r["issue"]: r for r in choice.read(receipts) if r["model"] == "fusion"}
        assert index.keys() == items.keys()
        for key, rows, vectors in transfer.stream(wave, cache, items):
            receipt = index.pop(key)
            assert receipt.get("order", receipt.get("candidate_order")) == row_hash(
                rows
            )
            assert (
                hashlib.sha256(vectors["fusion"].astype("<f8").tobytes()).hexdigest()
                == receipt["scores"]
            )
            yield key, rows, {k: vectors[k] for k in ("initialized", "fusion")}
        assert not index
    else:
        with lzma.open(ROOT / wave / "methods.tsv.xz", "rt") as f:
            reader = csv.reader(f, delimiter="\t")
            assert next(reader) == choice.HEADER
            for key, group in groupby(reader, lambda r: r[0]):
                if key in items:
                    rows = list(group)
                    yield (
                        key,
                        rows,
                        {"initialized": np.array([float(r[4] or 0) for r in rows])},
                    )


def run(wave, descriptions, sources, cache, dest):
    folder = ROOT / wave
    refs = transfer.indexed(folder / "all-audit.csv")
    assert refs.keys() == descriptions.keys()
    items = {k: v for k, v in refs.items() if int(v["primary"])}
    assert len(items) == dict(choice.PRIMARY, fourteenth=79, fifteenth=8)[wave]
    queries = dict(zip(items, observe([descriptions[k] for k in items]), strict=True))
    census = transfer.indexed(ROOT.parents[1] / "results" / (wave + "-census.csv"))
    labels = defaultdict(set)
    for r in choice.tsv(folder / "targets.tsv.gz"):
        labels[r["issue"]].add(r["method"])
    out = []
    matches = []
    for key, rows, bases in candidates(wave, items, cache):
        ref = items[key]
        assert len(rows) == len({r[1] for r in rows}) == int(ref["pool"])
        logs, headers, frames = queries.pop(key)
        extra = recover(descriptions[key], logs)
        initial = logs + headers
        views = query(initial, frames), query(initial + extra, frames)
        files = sources(census[key]) if any(views) else {}
        evidence, invalid = matrices(rows, files, views)
        del files
        y = choice.labels_for([r[2] for r in rows], labels[key])
        assert len(labels[key]) == int(ref["gold"]) and int(y.sum()) == int(
            ref["mapped"]
        )
        assert choice.place(bases["initialized"], y) == int(ref["initialized"])
        mask = evidence[1].any(axis=1)
        for i in np.flatnonzero(mask):
            matches.append(
                dict(
                    wave=wave,
                    issue=key,
                    id=rows[i][1],
                    method=rows[i][2],
                    edited=int(y[i]),
                    path=rows[i][18],
                    **dict(zip(KINDS, evidence[1, i], strict=True)),
                )
            )
        for name, vec in bases.items():
            prior = choice.place(vec, y)
            assert np.isfinite(vec).all()
            record = {
                "wave": wave,
                "issue": key,
                "repo": ref["repo"],
                "base": name,
                "pool": len(rows),
                "observed": len(initial),
                "additions": len(extra),
                "invalid": invalid,
                "before": " ".join(views[0]),
                "after": " ".join(views[1]),
                "marked": int(mask.sum()),
                "edited": int((y & mask).sum()),
                "baseline": prior,
            }
            for tag, mat, use in [
                ("original", evidence[0], False),
                ("recovered", evidence[1], False),
                ("paths", evidence[1], True),
            ]:
                rank = choice.place(order(vec, mat, rows, use), y)
                assert mat.any() or rank == prior
                record[tag] = rank
            out.append(record)
    assert not queries
    dest.mkdir(parents=True, exist_ok=True)
    choice.save(dest / (wave + ".csv"), out)
    with (dest / (wave + "-matches.tsv")).open("w") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=["wave", "issue", "id", "method", "edited", "path", *KINDS],
            delimiter="\t",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(matches)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    from .ninth import descriptions
    from .ninth_graph import sources, wave

    with threadpool_limits(1):
        run(
            wave,
            descriptions(),
            sources,
            Path(sys.argv[2]),
            Path("whole/results/failure-signals"),
        )
