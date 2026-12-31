"""Independent snapshot audit. IDs use line anchors local to ONE revision only."""
from difflib import SequenceMatcher
from pathlib import Path
import hashlib
import re
import subprocess
import tempfile

from evidence import CASES, HERE, load_case, require


def spans(cases):
    with tempfile.TemporaryDirectory() as work:
        paths = []
        for case, (_, old, new, patch) in cases.items():
            changed = {p for p in old if old[p] != new[p]}
            require(changed == set(re.findall(r"^--- a/(.*)$", patch, re.M)), case)
            for tag, tree in (("old", old), ("new", new)):
                for p in sorted(changed):
                    rel = f"{case}/{tag}/{p}"
                    file = Path(work) / rel
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_bytes(tree[p])
                    paths.append(rel)
        out = subprocess.check_output(["java", str(HERE / "Spans.java"), *paths], cwd=work, text=True)
    table = {p: [] for p in paths}
    for line in out.splitlines():
        p, lo, hi, key = line.split("\t")
        table[p].append((int(lo), int(hi), key))
    require(all(table.values()), "unparsed file")
    return table


def owner(table, line):
    matches = sorted((hi - lo, lo, hi, label) for lo, hi, label in table if lo <= line <= hi)
    if not matches or (len(matches) > 1 and matches[0][0] == matches[1][0]):
        return None
    _, lo, hi, label = matches[0]
    return f"{label}@{lo}-{hi}"


def adjacent(table, cut):
    left = owner(table, cut)
    if left and left == owner(table, cut + 1):
        return left
    return None


def code(s):
    # Narrow heuristic for these seven pairs, inspected separately for mixed comments.
    return s.strip() and not s.lstrip().startswith(("//", "*", "/*"))


def blob(b):
    return hashlib.sha1(f"blob {len(b)}\0".encode() + b).hexdigest()


def strict_context(old_lines, header, lines, index):
    """Apply B's complete old-context and two-neighbour requirements using our parser."""
    proposed = int(re.search(r" \+(\d+)", header)[1]) - 1
    context = [line[1:].rstrip("\r\n") for line in lines if line[0] in " +"]
    size = len(context)
    if not size:
        return "missing"
    if old_lines[proposed:proposed + size] == context:
        start = proposed
    else:
        matches = [i for i in range(len(old_lines)) if old_lines[i:i+size] == context]
        if len(matches) != 1:
            return "multiple" if matches else "missing"
        start, = matches
    from itertools import groupby
    pos = start
    for same, chunk in groupby(lines, key=lambda x: x.startswith(" ")):
        group = list(chunk)
        if same:
            pos += len(group)
            continue
        consumed = [line[1:] for line in group if line[0] == "+"]
        edited = [pos+n+1 for n,line in enumerate(consumed) if code(line)]
        if edited:
            if not all(owner(index, n) for n in edited):
                return "outside"
        elif any(line[0] == "-" and code(line[1:]) for line in group) and not adjacent(index, pos):
            return "gap_without_shared_owner"
        pos += len(consumed)
    return "exact" if start == proposed else "relocated"


def inspect_file(old, new, block, before, after):
    fixed_id, isolated_id = re.search(r"^index (\w+)\.\.(\w+)", block, re.M).groups()
    require(blob(new).startswith(fixed_id), "unexpected fixed Git blob")
    a, b = old.decode().splitlines(), new.decode().splitlines()
    # Check the MIT benchmark's reverse patch against the fixed blob, independently of upstream.
    fixed_lines = new.decode().splitlines(keepends=True)
    reconstructed = fixed_lines.copy()
    strict = []
    for chunk in reversed(re.split(r"^@@ ", block, flags=re.M)[1:]):
        header, *lines = chunk.splitlines(keepends=True)
        start = int(re.match(r"-(\d+)", header)[1]) - 1
        strict.append(strict_context(a, header, lines, before))
        src = [s[1:] for s in lines if s[0] in " -"]
        dst = [s[1:] for s in lines if s[0] in " +"]
        require(fixed_lines[start:start + len(src)] == src, "reverse context drift")
        reconstructed[start:start + len(src)] = dst
    benchmark = "".join(reconstructed).encode()
    report = {"strict_old_context": strict[::-1], "isolated_matches_header": blob(benchmark).startswith(isolated_id),
              "upstream_old_equals_isolated": old == benchmark, "edits": []}
    for op, i, j, k, l in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        removed = [n + 1 for n in range(i, j) if code(a[n])]
        added = [n + 1 for n in range(k, l) if code(b[n])]
        if not (removed or added):
            continue
        pre = {owner(before, n) for n in removed} - {None}
        if i == j:
            pre = {adjacent(before, i)} - {None}
        post = {owner(after, n) for n in added} - {None}
        report["edits"].append({"op": op, "old_0based_half_open": [i, j],
                                "new_0based_half_open": [k, l], "old": sorted(pre), "new": sorted(post)})
    return report


def run(data):
    cases = {case: load_case(data, case) for case in CASES}
    table = spans(cases)
    output = {}
    for case, (info, old, new, patch) in cases.items():
        files = {}
        direct, gap = set(), set()
        for block in re.split("^diff --git ", patch, flags=re.M)[1:]:
            p = re.search("^--- a/(.*)$", block, re.M)[1]
            record = inspect_file(old[p], new[p], block, table[f"{case}/old/{p}"], table[f"{case}/new/{p}"])
            files[p] = record
            for edit in record["edits"]:
                dest = gap if edit["op"] == "insert" else direct
                dest.update((p, m) for m in edit["old"])
        accepted = all(status in {"exact", "relocated"} for f in files.values()
                       for status in f["strict_old_context"])
        output[case] = {**info, "strict_context_admissible": accepted, "files": files, "old_targets": len(direct | gap),
                        "direct": len(direct), "gap_only": len(gap - direct), "both": len(direct & gap)}
    return output
