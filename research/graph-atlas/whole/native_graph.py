"""Generate one intake-19 native graph at a time. See whole/NATIVE.md."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sys
import zlib

from whole.native_sources import cases, inventory, read_blob, sha
from whole.native_syntax import ACCESS, EXPORTED, analyze

HEADER = ["unit", "error_roots", "parsed", "scope", "class", "function", "lambda", "prototype", "parameter",
          "field", "global", "local", "static", "unknown_decl", "error", "missing", "residual",
          "diagnostic_files", "contains", "init", "read", "write", "update", "call",
          "indirect_call", "indirect_write", "indirect_update", "candidate", "symbol",
          "reads", "writes", "calls"]
STATES = ("lexical", "unique", "ambiguous", "unknown")
HEADER.extend(kind + "_" + state for kind in sorted(ACCESS) for state in STATES)


def encode(data):
    return json.dumps(data, ensure_ascii=True, separators=(",", ":")).encode()


def syntax(scratch, key, lang):
    # The cache contains no graph edges between files. Always rebuild those per snapshot.
    raw = read_blob(scratch / "blobs", key)
    folder = scratch / ("syntax-" + sha(Path("whole/native_syntax.py").read_bytes())[:14])
    folder.mkdir(exist_ok=True)
    file = folder / (key + "." + lang)
    if not file.exists():
        packed = encode(analyze(raw, lang))
        tmp = file.with_suffix("." + lang + ".part")
        tmp.write_bytes(zlib.compress(packed, 1))
        tmp.replace(file)
    packed = zlib.decompress(file.read_bytes())
    return json.loads(packed), sha(packed)


def family(kind):
    return "fn" if kind in ("function", "prototype", "call") else "var"


def symbols(nodes):
    for i, rec in enumerate(nodes):
        if rec[0] in EXPORTED and rec[6]:
            yield (family(rec[0]), rec[6]), i


def global_index(files):
    result = defaultdict(list)
    for fid, nodes in files:
        for key, i in symbols(nodes):
            result[key].append(f"{fid}.{i}")
    return result


def graph_file(fid, nodes, index, counts):
    """Emit ASCII rows with graph IDs. Uncertain references never pick a first candidate."""
    lines = []
    local = defaultdict(list)
    ids = [f"{fid}.{i}" for i in range(len(nodes))]
    for i, (kind, parent, start, end, lo, hi, name, static, qualified) in enumerate(nodes):
        assert -1 <= parent < i and start <= end and lo <= hi
        counts[kind] += 1
        counts["static"] += static
        ident = ids[i]
        label = json.dumps(name, ensure_ascii=True) if name else '""'
        lines.append(f"N\t{ident}\t{kind}\t{start}\t{end}\t{lo}\t{hi}\t{label}\t{static}\t{qualified}\n")
        owner = ids[parent] if parent >= 0 else "F" + str(fid)
        lines.append(f"E\tcontains\t{owner}\t{ident}\n")
        counts["contains"] += 1
        if kind in ("parameter", "local") and name:
            local[parent, name].append(i)
        if kind == "init":
            lines.append(f"E\twrites\t{ident}\t{owner}\tinit\n")
            counts["writes"] += 1
        if kind not in ACCESS:
            continue
        choices = []
        p = parent
        # A local declaration is considered only after its name begins.
        while p >= 0 and kind != "call" and not qualified:
            choices = local.get((p, name), ())
            if choices:
                break
            p = nodes[p][1]
        if choices:
            refs = [ids[j] for j in choices]
            state = "lexical" if len(refs) == 1 else "ambiguous"
        else:
            refs = index.get((family(kind), name), ())
            state = ("unknown" if not refs else "unique" if len(refs) == 1 else "ambiguous")
        counts[kind + "_" + state] += 1
        if len(refs) == 1:
            target = refs[0]
        elif choices:
            target = "L" + ident
            lines.append(f"S\t{target}\tvar\t{label}\n")
            counts["symbol"] += 1
            for ref in refs:
                lines.append(f"E\tcandidate\t{target}\t{ref}\n")
                counts["candidate"] += 1
        else:
            target = "S" + family(kind) + ":" + label
            if not refs:
                target = "U" + ident
                lines.append(f"S\t{target}\t{family(kind)}\t{label}\n")
                counts["symbol"] += 1
        if kind in ("read", "update"):
            lines.append(f"E\treads\t{target}\t{ident}\t{state}\n")
            counts["reads"] += 1
        if kind in ("write", "update", "call"):
            edge = "calls" if kind == "call" else "writes"
            lines.append(f"E\t{edge}\t{ident}\t{target}\t{state}\n")
            counts[edge] += 1
    return "".join(lines).encode()


def groups(index, counts):
    for (fam, name), refs in sorted(index.items()):
        if len(refs) <= 1:
            continue
        label = json.dumps(name, ensure_ascii=True)
        target = "S" + fam + ":" + label
        counts["symbol"] += 1
        counts["candidate"] += len(refs)
        yield (f"S\t{target}\t{fam}\t{label}\n" +
               "".join(f"E\tcandidate\t{target}\t{ref}\n" for ref in refs)).encode()


def build(row, files, scratch, out=None):
    counts = Counter()
    coverage, graph = hashlib.sha256(), hashlib.sha256()
    unsupported = Counter()
    missing = 0
    inputs = []
    for path, (fid, key, lang) in sorted(files.items()):
        status = lang
        if not (scratch / "blobs" / key).exists():
            missing += 1
            status = "absent"
        else:
            read_blob(scratch / "blobs", key)
            if lang == "unsupported":
                unsupported[path.rsplit(b".", 1)[-1].lower().decode()] += 1
            else:
                inputs.append((fid, key, lang))
        coverage.update(encode([path.hex(), fid, key, status]) + b"\n")

    def emit(raw):
        graph.update(raw)
        if out is not None:
            out.write(raw)

    index = global_index((f, syntax(scratch, k, l)[0]) for f, k, l in inputs)
    emit(encode(["file_graph", row["file_graph"]]) + b"\n")
    for group in groups(index, counts):
        emit(group)
    for f, k, l in inputs:
        nodes, check = syntax(scratch, k, l)
        emit(f"F\t{f}\t{k}\t{l}\t{check}\n".encode())
        roots = [r[0] for r in nodes if r[1] == -1]
        if "unit" not in roots:
            assert "error" in roots, (k, roots)
            counts["error_roots"] += 1
        counts["parsed"] += 1
        counts["diagnostic_files"] += any(r[0] in ("error", "missing", "residual") for r in nodes)
        emit(graph_file(f, nodes, index, counts))
    assert counts["unit"] + counts["error_roots"] == counts["parsed"] == len(inputs)
    assert len(inputs) + missing + unsupported.total() == len(files)
    assert not (counts.keys() - set(HEADER)), counts.keys() - set(HEADER)
    for access in ACCESS:
        assert counts[access] == sum(counts[access + "_" + s] for s in STATES)
    assert counts["calls"] == counts["call"]
    assert counts["reads"] == counts["read"] + counts["update"]
    assert counts["writes"] == counts["write"] + counts["update"] + counts["init"]
    return {**{k: row[k] for k in ("issue", "repo", "parent", "file_graph", "native")},
            "verified": len(files) - missing, "absent": missing,
            "unsupported": unsupported.total(), "extensions": encode(unsupported).decode(),
            "c": sum(l == "c" for f, k, l in inputs), "cpp": sum(l == "cpp" for f, k, l in inputs),
            **{k: counts[k] for k in HEADER}, "coverage_sha256": coverage.hexdigest(),
            "graph_sha256": graph.hexdigest()}


def main():
    assert __debug__
    for package, expected in (("tree-sitter", "0.27.0"), ("tree-sitter-c", "0.24.2"),
                              ("tree-sitter-cpp", "0.23.4")):
        assert version(package) == expected
    ap = argparse.ArgumentParser()
    ap.add_argument("mirrors", type=Path)
    ap.add_argument("scratch", type=Path)
    ap.add_argument("section")
    ap.add_argument("--emit", action="store_true")
    args = ap.parse_args()
    selected = cases(args.section)
    if args.emit and len(selected) != 1:
        ap.error("select an individual issue for --emit")
    writer = None
    for row in selected:
        metrics = build(row, inventory(args.mirrors, row), args.scratch,
                        sys.stdout.buffer if args.emit else None)
        if not args.emit:
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=metrics, lineterminator="\n")
                writer.writeheader()
            writer.writerow(metrics)
            sys.stdout.flush()
        print(row["issue"], metrics["parsed"], metrics["absent"], metrics["graph_sha256"],
              file=sys.stderr, flush=True)


if __name__ == "__main__":
    main()
