"""Independent sample with a Java 21 compiler. No output of repository source or diagnostics."""

import base64
import hashlib
import subprocess
import tempfile
import zlib
from collections import Counter, defaultdict

from common import HERE, cohort, root, write
from frozen import Frozen

JAVA = ["java", "-XX:ActiveProcessorCount=1", "-Xmx290m"]


def run(case, work):
    # No label or log information used in sampling.
    repo = case["repo"]
    resolver = Frozen(case)
    resolver.snapshot(case)
    target = sorted(range(len(resolver.files)), key=lambda i: (resolver.files[i], i))[
        :96
    ]
    lines = zlib.decompress(
        (root(case) / "trees" / case["parent"]).read_bytes()
    ).splitlines()
    src = bytearray()
    inputs = {}
    for f in target:
        sha = resolver.files[f]
        filename = lines[f].decode().split("/")[-1].split("\t")[-1]
        data, defs, calls, _ = resolver.blob(sha)
        assert (
            hashlib.sha1(
                b"blob " + str(len(data)).encode() + b"\x00" + data
            ).hexdigest()
            == sha
        )
        if data.decode("utf8", "replace").encode() != data:
            continue
        src.extend(
            str(f).encode()
            + b"\t"
            + filename.encode()
            + b"\t"
            + base64.b64encode(data)
            + b"\n"
        )
        inputs[f] = (defs, calls)
    out = subprocess.check_output([*JAVA, "-cp", work, "Inspect"], input=src)
    audit = Counter()
    indexed = defaultdict(list)
    for f, (_, calls) in inputs.items():
        for call in calls:
            indexed[f, call[2], call[-1]].append(call)
            audit["index_calls"] += 1
    rows = [tuple(map(int, s.split())) for s in out.splitlines()]
    repeats = Counter((f, off, n) for f, off, kind, n, *_ in rows if kind < 2)
    for f, off, kind, n, inside, problem, target, byte, external in rows:
        if kind >= 2:
            audit["explicit_ctor" if kind == 2 else "method_ref"] += 1
            continue
        audit["compiler_calls"] += 1
        audit["compiler_args"] += n
        key = f, off, n
        if not inside:
            audit["outside_method"] += 1
        if key not in indexed:
            audit["not_indexed"] += 1
            if inside:
                audit["not_indexed_inside"] += 1
            continue
        if len(indexed[key]) > 1 or repeats[key] > 1:
            audit["collision"] += 1
            continue
        call = indexed[key][0]
        audit["aligned"] += 1
        audit["aligned_args"] += n
        hits, strong = resolver.resolve(call)
        points = {resolver.method_key(g, m) for g, m in hits}
        mode = (
            ("typed" if strong else "weak") + ("_one" if len(hits) == 1 else "_many")
            if hits
            else "none"
        )
        audit[mode] += 1
        if problem:
            audit["error_at_call"] += 1
            continue
        if external:
            audit["jdk"] += 1
            audit[mode + "_jdk"] += 1
        elif target >= 0:
            if byte not in {d[5] for d in inputs[target][0]}:
                audit["target_unmapped"] += 1
                continue
            audit["source"] += 1
            audit[mode + "_source"] += 1
            if (target, byte) in points:
                audit["source_hit"] += 1
                audit[mode + "_hit"] += 1
            if target != f:
                audit["cross_source"] += 1
                audit["cross_hit"] += int((target, byte) in points)
        else:
            audit["unknown"] += 1
    resolver.close()
    print(
        repo,
        len(inputs),
        audit["compiler_calls"],
        audit["source"],
        audit["jdk"],
        flush=True,
    )
    return {"issue": case["key"], "repo": repo, "files": len(inputs), **audit}


def main():
    with tempfile.TemporaryDirectory() as work:
        subprocess.run(
            [
                *JAVA,
                "-m",
                "jdk.compiler/com.sun.tools.javac.Main",
                "-proc:none",
                "-d",
                work,
                str(HERE / "Inspect.java"),
            ],
            check=True,
        )
        result = []
        for cases in cohort().values():
            chosen = sorted(cases, key=lambda x: x["key"])[len(cases) // 2]
            result.append(run(chosen, work))
    fields = sorted({k for r in result for k in r} - {"issue", "repo", "files"})
    write(
        HERE / "compiler.csv",
        ({k: r.get(k, 0) for k in ["issue", "repo", "files", *fields]} for r in result),
    )


if __name__ == "__main__":
    main()
