"""Run a second template and frame pass over all source paths after intake 20."""

import hashlib
import html
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from whole.body_signal import observe, row_hash
from whole.literal_sites import compile_scanner, fixture, matches, scan
from whole.routes_extract import keyed, read, sha, write
from whole.routes_seal import batches

ROOT = Path("whole/results/twentieth")
STACK = re.compile(r"\b([\w.$]+)\.([\w$<>]+)\(([\w$]+)\.java:(\d+)\)")
BRACKET = re.compile(r"^\s*(?:TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b\s+\[[^\]]+\]")
CHANNELS = ("logs", "headers", "brackets", "stack")


def stack(text):
    frames = set()
    for cls, method, file, ln in STACK.findall(html.unescape(html.unescape(text))):
        if not 0 < int(ln) < 2**31:
            continue
        if method == "<init>":
            method = cls.split("$")[-1].split(".")[-1]
        if method.startswith("lambda$"):
            method = method.split("$")[1]
        package = cls.rpartition(".")[0].replace(".", "/")
        frames.add((package, file, method, int(ln)))
    return sorted(frames)


def locations(methods, frames):
    by_key = defaultdict(list)
    for name in methods:
        path, tail = name.rsplit(":", 1)
        span, method = tail.split(" ", 1)
        stem = path.rsplit("/", 1)[-1][:-5]
        if (stem, method) in frames:
            lo, hi = map(int, span.split("-"))
            by_key[stem, method].append((path, lo, hi, name))
    return by_key


def stack_hits(by_key, frames):
    for package, stem, method, line in frames:
        suffix = "/" + (package + "/" if package else "") + stem + ".java"
        yield {name for path, lo, hi, name in by_key.get((stem, method), ())
               if ("/" + path).endswith(suffix) and lo <= line <= hi}


def literal_hits(sites, logs, headers):
    groups = defaultdict(set)
    for (kind, i), hits in matches(sites, logs, headers).items():
        channel = "headers" if kind == "exception" else "logs"
        groups[channel, i].update(m for m, *_ in hits)
    return {c: [groups[c, i] for i in range(len(events))]
            for c, events in (("logs", logs), ("headers", headers))}


def summarize(methods, roles, prod, groups, channel):
    selected, ambiguous = set(), 0
    role = 2 if channel == "stack" else 1
    for hit in groups:
        if len(hit) == 1 and methods[next(iter(hit))] == 1:
            selected.update(hit)
        elif hit:
            ambiguous += 1
    reached = {m for m in selected if roles[m] & role}
    additional = selected - reached
    return {"events": len(groups), "matched": sum(bool(v) for v in groups),
            "ambiguous": ambiguous, "single": len(selected), "known": len(reached),
            "extra": len(additional), "production_extra": len(additional & prod),
            "new_any_root": sum(roles[m] == 0 for m in additional),
            "new_production_root": sum(roles[m] == 0 for m in additional & prod),
            "selected_sha": sha("".join(m + "\n" for m in sorted(selected)).encode())}


def evidence(reports, roots, line_quality):
    signals = {}
    for k, (logs, headers, _) in zip(reports, observe(list(reports.values())), strict=True):
        accepted = set(logs)
        extras = [s[:2000] for s in reports[k].splitlines() if BRACKET.search(s) and s[:2000] not in accepted]
        assert len(extras) == int(line_quality[k]["bracket_lines"])
        frames = stack(reports[k])
        assert len({f[1:] for f in frames}) == int(roots[k]["positions"])
        assert len(logs) == int(roots[k]["lines"])
        signals[k] = (logs, headers, extras, frames)
    return signals


def run(cp, output):
    from atlas.ninth import descriptions, wave
    from atlas.ninth_graph import by_key, sources

    assert wave == "twentieth"
    graphs = {r["issue"]: r for r in read(ROOT / "graphs.csv") if r["view"] == "all"}
    fixed = {r["issue"]: r["candidate_order"] for r in read(ROOT / "receipts.csv") if r["model"] == "registered"}
    roots = keyed(Path("results/type-anchors.csv"))
    checks = keyed(ROOT / "source-content.csv")
    pins = by_key("twentieth-census")
    signals = evidence(descriptions(), roots, keyed(ROOT / "line-quality.csv"))
    assert len(pins) == 39 and graphs.keys() == signals.keys() == pins.keys() == fixed.keys() == checks.keys()
    peers = defaultdict(list)
    for k in sorted(pins):
        peers[pins[k]["repo"]].append(k)
    negatives = {}
    for group in peers.values():
        if len(group) > 1:
            negatives.update(zip(group, group[1:] + group[:1], strict=True))
    data, inventory, remaining = [], [], set(pins)
    for k, rows in batches(wave, remaining.copy()):
        remaining.remove(k)
        assert row_hash(rows) == fixed[k]
        pin, g = pins[k], graphs[k]
        assert pin["parent"] == g["parent"] and pin["java_manifest_sha256"] == g["manifest"]
        files = sources(pin)
        h = hashlib.sha256()
        for path, raw in sorted(files.items()):
            h.update(path.encode() + b"\0" + hashlib.sha256(raw).digest())
        assert h.hexdigest() == checks[k]["path_content_sha256"] and len(files) == int(g["parsed"])
        methods, sites, errors, digest = scan(files, cp)
        assert methods == Counter(r[2] for r in rows if r[1].isdigit()), k
        assert methods.total() == int(g["methods"])
        roles = {r[2]: int(r[15]) for r in rows if r[1].isdigit() and methods[r[2]] == 1}
        prod = {r[2] for r in rows if r[1].isdigit() and r[3] == "1" and r[2] in roles}
        inventory.append({"issue": k, "files": len(files), "methods": methods.total(), "errors": errors,
                          "literals": len(sites), "syntax_digest": digest, "order": fixed[k]})
        del files, rows
        sources_for_case = [k] + ([negatives[k]] if k in negatives else [])
        wanted = {(stem, method) for s in sources_for_case for _, stem, method, _ in signals[s][3]}
        lookup = locations(methods, wanted)
        for source in sources_for_case:
            logs, headers, extras, frames = signals[source]
            groups = literal_hits(sites, logs, headers)
            groups["brackets"] = literal_hits(sites, extras, [])["logs"]
            groups["stack"] = list(stack_hits(lookup, frames))
            for channel in CHANNELS:
                summary = summarize(methods, roles, prod, groups[channel], channel)
                data.append(dict(issue=k, observation=source, same=int(k == source), channel=channel, **summary))
        print(k, inventory[-1]["files"], len(sites), flush=True)
        del methods, sites, roles, prod, lookup
    assert not remaining
    for path, rows in ((output / "inventory.csv", inventory), (output / "cases.csv", data)):
        if path.exists():
            assert read(path) == [{k: str(v) for k, v in r.items()} for r in rows]
        else:
            write(path, rows)


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 4
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    with tempfile.TemporaryDirectory(dir=sys.argv[2]) as scratch:
        cp = compile_scanner(Path(scratch))
        fixture(cp)
        run(cp, Path(sys.argv[3]).resolve())
