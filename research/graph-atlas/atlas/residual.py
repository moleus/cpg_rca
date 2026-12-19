"""Rank pre-fix methods using symptom terms left unexplained by observed sites."""

import csv
import gzip
import lzma
import re
from collections import Counter, defaultdict
from itertools import groupby
from math import log, sqrt
from pathlib import Path

from .witness import words

EXCEPTION = re.compile(
    r'^\s*(?:Caused by:\s*|Suppressed:\s*|Exception in thread "[^"]+"\s*)?'
    r"(?:[\w$]+\.)+[\w$]*(?:Exception|Error|Throwable)(?::|\s*$)"
)
FRAME = re.compile(r"^\s*at\s+(?:[\w.@-]+/)?([\w.$<>]+\([\w$]+\.java:\d+\))")
SPAN = re.compile(r"(.+\.java):(\d+)-(\d+) (.+)")
LITERAL = re.compile(r'"(?:\\.|[^"\\\n])*"')
VARIANTS = ("plain", "residual", "joint", "rotated")


def query_terms(lines, description):
    payload = words("\n".join(lines))
    frames = set()
    for line in description.splitlines():
        if EXCEPTION.match(line):
            payload.update(words(re.split(r"\s+at\s+[\w.$]+\s*\(", line[:2000])[0]))
        elif m := FRAME.match(line):
            frames.update(words(m[1]))
    return dict.fromkeys(frames, 0.4) | dict.fromkeys(payload, 1.0)


def documents(rows, files, query):
    lines, docs, active = {}, {}, set()
    counts = Counter(r["method"] for r in rows)
    for i, row in enumerate(rows):
        if not row["id"].isdigit():
            continue
        path, start, end, name = SPAN.fullmatch(row["method"]).groups()
        if path not in lines:
            lines[path] = re.split(rb"\r\n?|\n", files[path])
        lo, hi = int(start), int(end)
        if not 1 <= lo <= hi <= len(lines[path]):
            raise ValueError(f"unreadable declared span {row['method']}")
        body = b"\n".join(lines[path][lo - 1 : hi]).decode("utf8", "replace")
        identifiers = words(Path(path).stem + " " + name)
        terms = words(body)
        if int(row["all_role"]):
            active.update(identifiers | terms)
        if row["production"] != "1" or counts[row["method"]] != 1:
            continue
        literal = words(" ".join(LITERAL.findall(body)))
        weight = {
            t: 1 + (t in identifiers) + 0.5 * (t in literal)
            for t in (terms | identifiers) & query.keys()
        }
        docs[i] = path, weight, len(terms)
    return docs, active


def affinities(rows, docs, active, query):
    df = Counter(t for _, weights, _ in docs.values() for t in weights)
    idf = {
        t: log((len(docs) + 1) / (n + 1)) * query[t]
        for t, n in df.items()
        if 5 * n <= len(docs)
    }
    plain, residual, files = {}, {}, defaultdict(list)
    for i, (path, weights, size) in docs.items():
        if int(rows[i]["all_role"]):
            continue
        files[path].append(i)
        shared = sorted(weights.keys() & idf.keys())
        if len(shared) < 2:
            continue
        norm = sqrt(1 + size / 60)
        plain[i] = sum(weights[t] * idf[t] for t in shared) / norm
        residual[i] = (
            sum(weights[t] * idf[t] * (0.25 if t in active else 1) for t in shared)
            / norm
        )

    def route(i):
        d = int(rows[i]["all_raw_exact"])
        v = int(rows[i]["all_deep_values"])
        return 1 + (0.35 if d > 0 else 0) + (0.25 if v > 0 else 0)

    joint = {i: v * route(i) for i, v in residual.items()}
    rotated = {}
    for ids in files.values():
        ids.sort(key=lambda i: rows[i]["method"])
        for i, j in zip(ids, ids[1:] + ids[:1], strict=True):
            if j in residual:
                rotated[i] = residual[j] * route(i)
    return {"plain": plain, "residual": residual, "joint": joint, "rotated": rotated}


def positions(score):
    order = sorted(score, key=score.get, reverse=True)
    result = {}
    for _, tied in groupby(order, key=score.get):
        group = list(tied)
        result.update(dict.fromkeys(group, len(result) + len(group)))
    return result


def predict(rows, files, query):
    docs, active = documents(rows, files, query)
    evidence = affinities(rows, docs, active, query)
    prior = positions({i: float(r["prior_score"] or 0) for i, r in enumerate(rows)})
    orders = {"initialized": prior}
    for model in VARIANTS:
        extra = positions(evidence[model])
        orders[model] = positions(
            {
                i: 1 / (12 + p) + (0.85 / (12 + extra[i]) if i in extra else 0)
                for i, p in prior.items()
            }
        )
    return orders, evidence, len(docs), len(active & query.keys())


def assess(key, rows, gold, predictions, ref, links):
    orders, evidence, n, shared = predictions
    counts = Counter(r["method"] for r in rows)
    target = {
        i
        for i, r in enumerate(rows)
        if r["method"] in gold and counts[r["method"]] == 1
    }
    assert len(rows) == int(ref["pool"]) and len(target) == int(ref["mapped"])
    output = {
        k: ref[k] for k in ("issue", "repo", "unique", "outside", "pool", "mapped")
    }
    output.update(production=n, active_terms=shared)
    for model, rank in orders.items():
        output[model] = min((rank[i] for i in target), default=0)
        if model == "initialized":
            assert output[model] == int(ref[model]), key
            continue
        order = positions(evidence[model])
        output[model + "_matches"] = len(order)
        output[model + "_targets"] = len(target & order.keys())
        output[model + "_best"] = min(
            (order[i] for i in target & order.keys()), default=0
        )
        output[model + "_entries"] = sum(
            rank[i] <= 10 < orders["initialized"][i] for i in rank
        )
        for i in sorted(order):
            if order[i] <= 10 or rank[i] <= 10 or i in target:
                links.writerow(
                    [
                        key,
                        model,
                        rows[i]["method"],
                        int(i in target),
                        orders["initialized"][i],
                        order[i],
                        rank[i],
                    ]
                )
    return output


def main():
    from .fresh import build
    from .ninth import descriptions, wave, write_csv
    from .ninth_graph import sources
    from .report import by_key

    assert __debug__
    folder = Path("whole/results") / wave
    census = by_key(wave + "-census")
    inputs = descriptions()
    with (folder / "prior-audit.csv").open() as f:
        refs = {r["issue"]: r for r in csv.DictReader(f) if r["primary"] == "1"}
    assert refs
    gold = defaultdict(set)
    with gzip.open(folder / "targets.tsv.gz", "rt") as f:
        for t in csv.DictReader(f, delimiter="\t"):
            gold[t["issue"]].add(t["method"])
    out = {}
    with (
        lzma.open(folder / "methods.tsv.xz", "rt") as f,
        (folder / "residual-links.tsv").open("w") as details,
    ):
        links = csv.writer(details, delimiter="\t", lineterminator="\n")
        links.writerow(
            ["issue", "model", "method", "target", "prior", "evidence", "rank"]
        )
        for key, group in groupby(
            csv.DictReader(f, delimiter="\t"), lambda r: r["issue"]
        ):
            if key not in refs:
                continue
            assert key not in out
            rows = list(group)
            ref = refs[key]
            assert len(gold[key]) == int(ref["gold"])
            assert int(ref["parsed"]) == int(census[key]["regular_java"])
            assert sum(r["id"].isdigit() for r in rows) == int(ref["declarations"])
            query = query_terms(build.lines(inputs[key]), inputs[key])
            predictions = predict(rows, sources(census[key]), query)
            out[key] = assess(key, rows, gold[key], predictions, ref, links)
    assert out.keys() == refs.keys()
    write_csv(folder / "residual.csv", [out[k] for k in sorted(out)])


if __name__ == "__main__":
    main()
