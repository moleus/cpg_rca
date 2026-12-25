"""One service: join traces with the automaton results and the learned-model baselines.

usage: analyze.py <name> <traces.tsv> <lsa.tsv> <lsa stats> <project source dir> <out.json> <programs|tests>
"""
import ast
import json
import random
import signal
import statistics
import sys
import zlib
from collections import Counter
from pathlib import Path

name, traces_path, lsa_path, stats_path, source, out_path, mode = sys.argv[1:8]

# Learned baselines: the builders and acceptance adapters of the prototype's evaluation, verbatim.
tree = ast.parse((Path(source) / "eval/comparison/run.py").read_text())
wanted = {"AalpyDfaModel", "AalpyMcModel", "build_aalpy", "train_sequences"}
scope = {"canon": lambda s: s, "json": json, "time": __import__("time"), "Path": Path, "AALPY_END": "#end"}
for node in tree.body:
    if getattr(node, "name", None) in wanted:
        exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])), "run.py", "exec",
                     flags=__import__("__future__").annotations.compiler_flag), scope)


class TimeUp(Exception):
    pass


def alarm(*_):
    raise TimeUp


signal.signal(signal.SIGALRM, alarm)

rows = {}
for line in open(traces_path, encoding="utf-8"):
    ident, entry, kind, truth, events = line.rstrip("\n").split("\t")
    parsed = [e.split("\x03") for e in events.split("\x02")] if events else []
    rows[int(ident)] = {"entry": entry, "kind": kind, "truth": truth,
                        "symbols": tuple(f"{p[1]}:{p[2]}:{p[0]}" for p in parsed),
                        "alarm": any(p[0] in ("ERROR", "WARN") for p in parsed)}
FIELDS = ("lines full_reject plain_reject seg_methods seg_lines hit hit_earlier reachable tpl_reject "
          "unique matched wrong unresolved threads why foreign").split()
for line in open(lsa_path, encoding="utf-8"):
    parts = line.rstrip("\n").split("\t")
    row = rows[int(parts[0])]
    for field, value in zip(FIELDS, parts[2:]):
        row[field] = value if field == "why" else int(value)

checked = [r for r in rows.values() if "lines" in r]
healthy = [r for r in checked if r["kind"] == "healthy"]
seen = {}
for r in healthy:
    seen.setdefault(r["entry"], set()).add(r["symbols"])
for r in rows.values():
    if r["kind"] in ("healthy", "train"):
        seen.setdefault(r["entry"], set()).add(r["symbols"])
for r in checked:
    r["changed"] = r["symbols"] not in seen.get(r["entry"], set()) if r["kind"] != "healthy" else False


def share(items, test):
    items = list(items)
    return [sum(1 for x in items if test(x)), len(items)]


def flagged(r):
    return r["full_reject"] < 0 and r["plain_reject"] > 0


result = {"name": name, "stats": Path(stats_path).read_text().split()}
for kind in ("healthy", "faulty", "natural"):
    group = [r for r in checked if r["kind"] == kind]
    if not group:
        continue
    hits = [r for r in group if flagged(r)]
    result[kind] = {
        "n": len(group),
        "full_rejects": share(group, lambda r: r["full_reject"] > 0),
        "flagged": share(group, flagged),
        "changed_sequence": share(group, lambda r: r["changed"]),
        "error_or_warn": share(group, lambda r: r["alarm"]),
        "hit": share(hits, lambda r: r["hit"]),
        "hit_or_earlier": share(hits, lambda r: r["hit_earlier"]),
        "seg_methods_median": statistics.median([r["seg_methods"] for r in hits]) if hits else None,
        "seg_lines_median": statistics.median([r["seg_lines"] for r in hits]) if hits else None,
        "reachable_median": statistics.median([r["reachable"] for r in group]),
        "full_reject_places": Counter(r["why"] for r in group if r["full_reject"] > 0).most_common(8),
    }
lines = sum(r["lines"] for r in healthy)
result["healthy_checks"] = {
    "lines": lines,
    "template_full_rejects": share(healthy, lambda r: r["tpl_reject"] > 0),
    "true_site_not_in_template_candidates": [sum(r["wrong"] for r in healthy), lines],
    "lines_from_unresolved_template": [sum(r["unresolved"] for r in healthy), lines],
    "unique_position_after_line": [sum(r["unique"] for r in healthy), sum(r["matched"] for r in healthy)],
    "requests_with_2plus_threads": share(healthy, lambda r: r["threads"] > 1),
    "lines_from_loggers_outside": sum(r["foreign"] for r in healthy),
}

# ---- learned baselines ----
letters = {}


def encode(symbols):
    return [letters.setdefault(s, f"s{len(letters)}") for s in symbols]


if mode == "programs":
    folds = [([r for r in rows.values() if r["kind"] == "train"], checked)]
else:
    fold = lambda r: zlib.crc32(r["entry"].encode()) % 2
    folds = [([r for r in healthy if fold(r) != k], [r for r in checked if fold(r) == k]) for k in (0, 1)]

result["learned"] = {}
for variant in ("RPNI", "EDSM", "Alergia"):
    for size in (5, 20, None):
        counts = {"healthy": [0, 0], "faulty": [0, 0], "natural": [0, 0]}
        status, used = "ok", []
        for train, test in folds:
            distinct = sorted({r["symbols"] for r in train})
            random.Random(1).shuffle(distinct)
            chosen = distinct[:size] if size else distinct
            used.append(len(chosen))
            traces = {str(i): [{"message": s, "event_index": j} for j, s in enumerate(encode(t))]
                      for i, t in enumerate(chosen)}
            signal.alarm(240)
            try:
                model = scope["build_aalpy"](traces, list(traces), variant, Path("work/aalpy"))[0]
                signal.alarm(0)
            except (TimeUp, Exception) as error:  # a learner that fails is reported, not hidden
                signal.alarm(0)
                status = type(error).__name__ + ": " + str(error)[:80]
                break
            verdicts = {}
            for r in test:
                if r["kind"] not in counts:
                    continue
                if r["symbols"] not in verdicts:
                    verdicts[r["symbols"]] = not model.check(encode(r["symbols"]))[0]
                counts[r["kind"]][0] += verdicts[r["symbols"]]
                counts[r["kind"]][1] += 1
        result["learned"][f"{variant}-{size or 'all'}"] = {"status": status, "sequences": used, **counts}

Path(out_path).write_text(json.dumps(result, indent=1))
print(json.dumps(result))
