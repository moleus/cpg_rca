"""Generate Java plus an independent line-origin map. All public input stays local."""
import hashlib
import re
from pathlib import Path
import zipfile

CSV_URL = ("https://repo.maven.apache.org/maven2/org/apache/commons/commons-csv/"
           "1.10.0/commons-csv-1.10.0-sources.jar")
CSV_HASH = "94fa4e32ed1c1aeba053dfac8b69fb7f0d267a70c633ce85ed2a5fa9659be00f"
CSV_RECORD = "org/apache/commons/csv/CSVRecord.java"
FIX = "demo/Sample.java"
DATASETS = ("fixture", "csv")
# All builds use the same path except 'moved'. 'rank' changes only the
# staging layout. Names in the manifest are authoritative, never basenames.
RUNS = ("base", "repeat", "repeat2", "moved", "reverse", "rank", "rank2",
        "insert", "insert2", "swap", "swap2")

SAMPLE = """package demo;
public class Sample {
    static void hit(int n) {}
    static void hit(String s) {}
    static void via(Runnable r) { r.run(); }

    static void pick(int v) {
        hit(9); // @overloadA
    }
    static void pick(String v) {
        hit(9); // @overloadB
    }
    static void work() {
        hit(1); // @duplicateA
        hit(1); // @duplicateB
        hit("x"); // @targetA
        hit(2); // @targetB
        via(new Runnable() {
            public void run() { hit(3); } // @anonymousA
        });
        via(new Runnable() {
            public void run() { hit(3); } // @anonymousB
        });
    }
    static class Nested {
        static void work() {
            hit(1); // @nestedA
        }
    }
}
"""

OTHER = """package demo;
public class Keeper {
    static int inc(int x) { return x + 1; }
    static int twice(int x) { return inc(inc(x)); }
    static void work() {
        Sample.hit(1); // @nestedB
    }
}
"""

THIRD = """package extra;
public class Keeper {
    public static int twice(int x) { return x * 2; }
}
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def untagged(template):
    # Source-line labels exist only in the template. The CPG and matcher
    # never see them. Equal statements can even exchange places invisibly.
    return re.sub(r" // @\w+", "", template).encode()


def sources(dataset, jar):
    if dataset == "fixture":
        return {FIX: untagged(SAMPLE), "demo/Keeper.java": untagged(OTHER),
                "extra/Keeper.java": THIRD.encode()}
    assert dataset == "csv" and digest(Path(jar).read_bytes()) == CSV_HASH
    with zipfile.ZipFile(jar) as z:
        names = [s for s in z.namelist() if s.endswith(".java")]
        assert len(names) == len(set(names)) == 12
        return {s: z.read(s) for s in names}


def variant(original, run):
    """Preserve origin line numbers even for moved, byte-identical statements."""
    changed = FIX if FIX in original else CSV_RECORD
    data = {}
    lineage = {}
    for file, buf in original.items():
        rows = list(enumerate(buf.splitlines(keepends=True), 1))
        if file == changed and run.startswith("insert"):
            if file == FIX:
                rows[13:13] = [(None, b"        hit(1);\n")]
            else:
                rows[132:132] = [(None, b"    private static int identityProbe() { return 7; }\n")]
        if file == changed and run.startswith("swap"):
            if file == FIX:
                rows[6:12] = rows[9:12] + rows[6:9]   # overload declarations
                rows[13], rows[14] = rows[14], rows[13]  # same call, different lineage
                rows[17:23] = rows[20:23] + rows[17:20]  # anonymous bodies
            else:
                rows[132:154] = rows[142:154] + rows[132:142]  # two getters + docs
        data[file] = b"".join(row for _, row in rows)
        lineage[file] = {now: old for now, (old, _) in enumerate(rows, 1)}
    assert sum(data[f] != original[f] for f in data) == int(run.startswith(("insert", "swap")))
    return data, lineage


def layout(files, run):
    """Physical path -> canonical path. Dict insertion order is creation order."""
    order = sorted(files, reverse=run == "reverse" or run.startswith("rank"))
    if run.startswith("rank") or run == "forward":
        return {f"part{i:02}/{f}": f for i, f in enumerate(order)}
    return {f: f for f in order}


def tree_hash(files):
    return digest(b"".join(f.encode() + b"\0" + digest(files[f]).encode()
                           for f in sorted(files)))
