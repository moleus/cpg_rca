"""Compare the original immediate-parent tagger with the wrapper-aware traversal."""
from collections import Counter, defaultdict
from pathlib import Path
import sys
from whole.language_check import read, write


def compare(original, revised, group):
    a, b = [read(folder / (group+"-files.csv.xz")) for folder in (original, revised)]
    counts = defaultdict(Counter)
    for left, right in zip(a, b, strict=True):
        key = right["grammar"]
        for field in ("issue", "file", "blob", "size", "category", "ext", "grammar", "path_sha", "test",
                      "nodes", "contains", "missing", "error", "diagnostics"):
            assert left[field] == right[field], field
        counts[key]["views"] += 1
        counts[key]["changed"] += left["syntax"] != right["syntax"]
        for name, row in (("direct", left), ("wrapped", right)):
            for field in ("reads", "writes", "calls", "single_name", "ambiguous_name", "unresolved_names"):
                counts[key][name+"_"+field] += int(row[field])
    report = [dict(grammar=key, **counts[key]) for key in sorted(counts)]
    write(revised / (group+"-control.csv"), report)


if __name__ == "__main__":
    assert __debug__
    compare(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
