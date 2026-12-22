"""Replay complete source inventories and count possible log sites without patch evidence."""

import base64
import hashlib
import io
import os
import re
import struct
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

from whole.body_signal import observe, row_hash
from whole.routes_seal import batches
from whole.stored_graphs import read, sha, write

DIRECT = {"trace", "debug", "info", "warn", "warning", "error", "fatal", "log", "severe", "fine"}
LEVELS = {"warning": "WARN", "severe": "ERROR", "fine": "DEBUG"}
SPLIT = re.compile(r"\{\d*\}|%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]")
TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
ROOT = Path("whole/results/nineteenth")


def compile_scanner(folder):
    source = Path("whole/RouteSyntax.java").read_text()
    old = "if(!seen.add(unit.getSourceFile().getName()))"
    stop = 'throw new IOException("duplicate unit");'
    assert source.count(old) == source.count(stop) == 1
    source = source.replace(old, "{ " + old).replace(
        stop, stop + '\n new LogSites(unit,job,paths.get(unit.getSourceFile().getName())).scan(unit,""); }'
    )
    unit = folder / "RouteSyntax.java"
    unit.write_text(source)
    cp = os.environ["WHOLE_CLASSES"]
    subprocess.run(["java", "-XX:ActiveProcessorCount=1", "-m", "jdk.compiler/com.sun.tools.javac.Main",
                    "-proc:none", "-cp", cp, "-d", folder, unit, "whole/LogSites.java"], check=True)
    return os.pathsep.join([str(folder), cp])


def scan(files, cp):
    stream = io.BytesIO()
    paths = sorted(files)
    stream.write(struct.pack(">I", len(paths)))
    for path in paths:
        raw = files[path]
        name = path.encode()
        stream.write(struct.pack(">I", len(name)) + name + struct.pack(">II", 1, len(raw)))
        stream.write(raw)
    output = subprocess.check_output(
        ["java", "-Xmx3700m", "-XX:ActiveProcessorCount=1", "-cp", cp, "RouteSyntax"],
        input=stream.getvalue(),
    )
    methods, sites = Counter(), []
    errors = 0
    lines = output.decode().splitlines()
    assert lines.pop() == f"D\t{len(paths)}"
    for line in lines:
        kind, *items = line.split("\t")
        if kind.isnumeric():
            errors += 1
            continue
        path = paths[int(items[0]) - 1]
        method = path + ":" + items[1] if items[1] else ""
        if kind == "M":
            methods[method] += 1
        else:
            assert kind == "L"
            _, _, owner, op, at, encoded = items
            sites.append((path, method, owner, op, int(at), base64.b64decode(encoded, validate=True).decode()))
    assert all(not m or m in methods for _, m, *_ in sites)
    return methods, sites, errors, sha(output)


def classify(op):
    return "exception" if op == "exception" else "direct" if op in DIRECT else "wrapper"


def fragments(text):
    for fragment in SPLIT.split(text):
        parts = TOKEN.findall(fragment.casefold())
        if len(parts) >= 2 and sum(c.isalpha() for c in fragment) >= 8:
            yield " " + " ".join(parts) + " "


def matches(sites, logs, headers):
    indexed = defaultdict(list)
    for channel, events in (("logs", logs), ("headers", headers)):
        for i, line in enumerate(events):
            words = TOKEN.findall(line.casefold())
            text = " " + " ".join(words) + " "
            for w in set(words):
                indexed[channel, w].append((i, text, line))
    results = defaultdict(set)
    for path, method, owner, op, at, part in sites:
        kind = classify(op)
        channel = "headers" if kind == "exception" else "logs"
        for frag in fragments(part):
            for i, text, line in indexed.get((channel, frag.split()[0]), ()):
                if frag not in text:
                    continue
                if kind == "direct" and op != "log":
                    level = LEVELS.get(op, op.upper())
                    if not re.search(r"\b" + level + (r"(?:ING)?" if level == "WARN" else "") + r"\b", line):
                        continue
                if kind == "wrapper" and (not owner or " " + owner.casefold() + " " not in text):
                    continue
                results[kind, i].add((method, path, at, op))
    return results


def register(methods, sites, assigned, logs, headers):
    matches_by_kind = matches(sites, logs, headers)
    info = {}
    for kind in ("direct", "wrapper", "exception", "logger"):
        hits = defaultdict(set)
        for (c, i), locations in matches_by_kind.items():
            if kind == c or (kind == "logger" and c in ("direct", "wrapper")):
                hits[i].update(locations)
        names = {m for group in hits.values() for m, *_ in group if m and methods[m] == 1}
        unique = set()
        for group in hits.values():
            possible = {m for m, *_ in group}
            if len(possible) == 1:
                name, = possible
                if name in names:
                    unique.add(name)
        fields = {"events": len(hits), "methods": len(names), "unique": len(unique),
                  "extra": len(unique - assigned), "old": len(unique & assigned),
                  "unowned": sum(not m for group in hits.values() for m, *_ in group),
                  "digest": sha("".join(m + "\n" for m in sorted(unique)).encode())}
        info.update({kind + "_" + k: v for k, v in fields.items()})
    return info


def fixture(cp):
    files = {"m/A.java": b'''class A {
        void run() {
            traceOrDebug("Start : Enrich mediator");
            info("Lost property {}", 1);
            error("Bad " + 3 + " initialization failed");
            throw new IllegalStateException("unknown property value");
        }
        void second() { info("Lost property {}", 2); }
        String text = "a false match";
    }'''}
    methods, sites, errors, _ = scan(files, cp)
    assert not errors and methods.total() == 2
    logs = ["DEBUG - A Start : Enrich mediator", "INFO Lost property x", "ERROR initialization failed"]
    x = register(methods, sites, set(), logs, ["IllegalStateException: unknown property value"])
    assert x["logger_methods"] == x["direct_events"] == 2 and x["logger_events"] == 3
    assert x["logger_unique"] == x["wrapper_unique"] == x["exception_unique"] == 1
    negatives = ["INFO a false match", "DEBUG B Start : Enrich mediator", "WARN Lost property x"]
    assert not matches(sites, negatives, [])
    assert not matches(sites, ["ERROR initialization failedAgain"], [])


def run(cp, output):
    from atlas.ninth import descriptions, wave
    from atlas.ninth_graph import by_key, sources
    from whole.parser19 import parser

    assert wave == "nineteenth"
    meta = {(r["issue"], r["view"]): r for r in read(ROOT / "graphs.csv")}
    refs = {r["issue"]: r["path_content_sha256"] for r in read(ROOT / "source-content.csv")}
    parsers = {r["issue"]: r["parser"] for r in read(ROOT / "parser.csv")}
    fixed = {r["issue"]: r["order"] for r in read(ROOT / "pathmass.csv")}
    reports = descriptions()
    signals = dict(zip(reports, observe(list(reports.values())), strict=True))
    pins = by_key("nineteenth-census")
    assert len(signals) == 70 and signals.keys() == refs.keys() == parsers.keys() == pins.keys() == fixed.keys()
    groups = defaultdict(list)
    for k in sorted(pins):
        groups[pins[k]["repo"]].append(k)
    negatives = {}
    for group in groups.values():
        if len(group) > 1:
            negatives.update(zip(group, group[1:] + group[:1], strict=True))
    data = []
    remaining = set(pins)
    for k, rows in batches(wave, remaining.copy()):
        remaining.remove(k)
        assert row_hash(rows) == fixed[k]
        pin = pins[k]
        g = meta[k, "all"]
        assert pin["parent"] == g["parent"] and pin["java_manifest_sha256"] == g["manifest"]
        files = sources(pin)
        h = hashlib.sha256()
        for path, raw in sorted(files.items()):
            h.update(path.encode() + b"\0" + hashlib.sha256(raw).digest())
        assert h.hexdigest() == refs[k] and len(files) == int(g["parsed"])
        with parser(parsers[k]):
            methods, sites, errors, check = scan(files, cp)
        assert methods == Counter(r[2] for r in rows if r[1].isdigit()), k
        assert methods.total() == int(g["methods"])
        assigned = {r[2] for r in rows if r[1].isdigit() and int(r[15]) & 1}
        for source in [k] + ([negatives[k]] if k in negatives else []):
            logs, headers, _ = signals[source]
            counts = register(methods, sites, assigned, logs, headers)
            data.append({"issue": k, "observation": source, "paired": int(k == source),
                         "files": len(files), "methods": methods.total(), "errors": errors,
                         "literals": len(sites), "syntax_digest": check, "logged": len(assigned),
                         "logs": len(logs), "headers": len(headers), **counts})
        print(k, len(files), len(assigned), flush=True)
        del files
    assert not remaining
    write(output / "cases.csv", data)


def main(scratch, output):
    assert __debug__
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    with tempfile.TemporaryDirectory(dir=scratch) as root:
        cp = compile_scanner(Path(root))
        fixture(cp)
        if output != "fixtures":
            run(cp, Path(output).resolve())


if __name__ == "__main__":
    main(*sys.argv[2:])
