"""Enumerate the predefined edit groups against small, local behavioral checks."""
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path
import subprocess
import tempfile

from evidence import HERE, JAVAC, digest, load_case, require

PLAN = {
    "G4": ("RW", ("read", "write", "read write")),
    "G7": ("LI", ("long", "int", "long int")),
    "G9": ("WTA", ("stream", "tree", "stream tree", "stream tree adapter_stream adapter_tree",
                    "stream tree adapter_stream adapter_tree stream_true tree_true adapter_stream_true adapter_tree_true")),
    "Compress15": ("NC", ("empty", "empty different equal")),
}
FILES = {
    "G4": ("JsonReader.java", "JsonWriter.java"),
    "G9": ("JsonWriter.java", "JsonTreeWriter.java", "TypeAdapters.java"),
}


def subsets(group):
    return ["".join(s) for i in range(len(group) + 1) for s in combinations(group, i)]


def variants(case, old, new):
    group = PLAN[case][0]
    changes = sorted(k for k in old if new[k] != old[k])
    require(old.keys() == new.keys(), case)
    if case in FILES:
        files = FILES[case]
        require(sorted(Path(k).name for k in changes) == sorted(files), changes)
        units = {key: next(k for k in changes if Path(k).name == base) for key, base in zip(group, files)}
    else:
        path, = changes
        before, after = old[path].splitlines(True), new[path].splitlines(True)
        ops = SequenceMatcher(None, before, after, autojunk=False).get_opcodes()
        edits = [op for op in ops if op[0] != "equal"]
        expected = {"G7": [("replace", 953, 955), ("replace", 1181, 1183)],
                    "Compress15": [("replace", 668, 673), ("insert", 675, 675)]}
        require([x[:3] for x in edits] == expected[case], edits)
    for chosen in subsets(group):
        tree = old.copy()
        if case in FILES:
            for key in chosen:
                tree[units[key]] = new[units[key]]
        else:
            lines = before.copy()
            for key, (_, i, j, k, l) in reversed(list(zip(group, edits))):
                if key in chosen:
                    lines[i:j] = after[k:l]
            tree[path] = b"".join(lines)
        if chosen == group:
            require(tree == new, case)
        yield case, chosen or "-", tree


FIRST = "621e256c9573af8564be9eb46ebb0c5ca390052c:experiments/2026-12-31/q-ground-truth/"


def probe(job, initial=False):
    case, chosen, tree = job
    gson = case.startswith("G")
    name = "GsonProbe" if gson else "EqualityProbe"
    source_root = "gson/src/main/java/" if gson else "src/main/java/"
    with tempfile.TemporaryDirectory() as work:
        for path, data in tree.items():
            dest = Path(work) / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        # Recompile against these sources so overload resolution follows the chosen variant.
        source = HERE / (name + ".java")
        if initial:
            original = subprocess.check_output(["git", "show", FIRST + source.name], cwd=HERE)
            source = Path(work) / source.name
            source.write_bytes(original)
        command = JAVAC + ["-encoding", "UTF-8", "-classpath", "classes", "-d", "classes",
                           "-sourcepath", source_root, str(source)]
        if gson:
            command.extend(sorted(tree))
        proc = subprocess.run(command, cwd=work, capture_output=True, timeout=60)
        result = {"variant": chosen, "sources_sha256": digest(b"".join(
            k.encode() + b"\0" + digest(v).encode() for k, v in sorted(tree.items())))}
        if proc.returncode:
            if case == "G9" and chosen in ("T", "TA") and b"does not override" in proc.stderr:
                return {**result, "compile": "invalid_override"}
            raise RuntimeError(f"unclassified build failure {case} {chosen}: {proc.stderr[:500]!r}")
        raw = subprocess.check_output(["java", "-cp", "classes", name, case], cwd=work, text=True, timeout=15)
        checks = dict(row.split() for row in raw.splitlines())
        final_criterion = PLAN[case][1][-2 if initial and case == "G9" else -1]
        require(set(checks) == set(final_criterion.split()), checks)
        return {**result, "compile": "ok", "checks": checks}


def minimal(rows, tests):
    passing = [set(row["variant"].strip("-")) for row in rows
               if row["compile"] == "ok" and all(row["checks"][t] == "ok" for t in tests.split())]
    return [row["variant"] for row in rows if (s := set(row["variant"].strip("-"))) in passing
            and not any(p < s for p in passing)]


def run(data, initial=False):
    results = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for case, (group, criteria) in PLAN.items():
            _, old, new, _ = load_case(data, case)
            if initial and case == "G9":
                criteria = criteria[:-1]
            rows = list(pool.map(lambda job: probe(job, initial), variants(case, old, new)))
            require(len(rows) == 2 ** len(group) and rows[0]["compile"] == "ok", case)
            require(all(v == "ok" for v in rows[-1]["checks"].values()), case)
            minima = {criterion: minimal(rows, criterion) for criterion in criteria}
            results[case] = {"minima_executable": minima, "trials": rows}
    return results
