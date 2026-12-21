"""Frozen file-complete rank combinations for the next project cohort."""

import numpy as np

from whole.choice import HEADER, worst

PRIMARY = "isolated"
SEPARATE = frozenset({"ACE", "BIGTOP", "CLOUDSTACK", "FOP", "HTRACE", "TUSCANY"})
RELATED = frozenset(
    {
        "BCEL", "BEANUTILS", "BSF", "COLLECTIONS", "CSV", "DIGESTER",
        "EMAIL", "EXEC", "LANG", "MATH", "MRESOLVER",
    }
)


def family(key):
    prefix, number = key.split("-")
    if prefix not in SEPARATE | RELATED or not number.isdigit():
        raise ValueError("unregistered project or invalid case")
    return "separate" if prefix in SEPARATE else "related"


def promote(base, mark):
    if not mark.any():
        return base
    return len(base) * mark.astype(np.int64) - worst(base)


def order(rows, previous):
    n = len(rows)
    base = previous["union"]
    if not n or base.shape != (n,) or not np.isfinite(base).all():
        raise ValueError("incomplete diagnostic union")
    if any(len(r) != len(HEADER) or r[3] not in ("0", "1") for r in rows):
        raise ValueError("invalid candidate")
    cols = [HEADER.index("all_" + k) for k in ("raw_exact", "raw_methods", "deep_receiver")]
    exact, methods, deep = np.array([[int(r[i]) for i in cols] for r in rows]).T
    production = np.array([r[3] == "1" and not r[1].startswith("u") for r in rows])
    two = production & (exact == 2)
    isolated = two & (methods < 0) & (deep < 0)
    return {
        "two": promote(base, two),
        PRIMARY: promote(base, isolated),
    }, {"two": int(two.sum()), PRIMARY: int(isolated.sum())}
