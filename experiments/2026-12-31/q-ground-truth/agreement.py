"""Pre-adjudication measures on two independently completed, sealed forms."""
import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean

from evidence import require

STATUSES = {"localizable", "partial", "absent", "unresolved", "no_cause"}


def normalize(form):
    by_id = {}
    for r in form:
        require(set(r) == {"case", "status", "sets", "basis"}, "unexpected fields")
        key = r["case"]
        require(isinstance(key, str) and key and key not in by_id, "missing or duplicate key")
        status = r["status"]
        require(status in STATUSES and isinstance(r["basis"], str) and r["basis"].strip(), key)
        groups = r["sets"]
        require(isinstance(groups, list) and (status == "localizable") == bool(groups), key)
        for group in groups:
            require(isinstance(group, list) and group and all(isinstance(m, str) and m.strip()
                    and m.strip() == m for m in group) and len(group) == len(set(group)), key)
        family = frozenset(frozenset(g) for g in groups)
        require(len(family) == len(groups) and not any(g < h for g in family for h in family), key)
        by_id[key] = status, family
    require(by_id, "empty form")
    return by_id


def category(decision):
    status, groups = decision
    if status != "localizable":
        return status
    if len(groups) > 1:
        return "alternatives"
    return "joint" if len(next(iter(groups))) > 1 else "single"


def categorical(pairs):
    n = len(pairs)
    left, right = (Counter(k) for k in zip(*pairs))
    matches = sum(a == b for a, b in pairs)
    expected_n2 = sum(v * right[k] for k, v in left.items())
    den = n*n - expected_n2
    return {"n": n, "equal": matches, "observed": round(matches/n, 6),
            "expected": round(expected_n2/(n*n), 6),
            "kappa": round((matches*n-expected_n2)/den, 6) if den else None,
            "matrix": {a: dict(Counter(y for x, y in pairs if x == a)) for a in sorted(left)}}


def compare(form_a, form_b, panel=None):
    a, b = normalize(form_a), normalize(form_b)
    require(a.keys() == b.keys(), "different panels")
    if panel is not None:
        require(panel.keys() == a.keys(), "incomplete panel")
        for key in a:
            allowed = panel[key]
            require(isinstance(allowed, list) and all(isinstance(m, str) for m in allowed)
                    and len(allowed) == len(set(allowed)), key)
            require(all(g <= set(allowed) for g in a[key][1] | b[key][1]), "ID outside pre-fix snapshot")
    pairs = [(a[k], b[k]) for k in sorted(a)]
    joint = [(x[1], y[1]) for x, y in pairs if x[0] == y[0] == "localizable"]
    unions = [(frozenset().union(*u), frozenset().union(*v)) for u, v in joint]
    return {"status": categorical([(x[0], y[0]) for x, y in pairs]),
            "category": categorical([(category(x), category(y)) for x, y in pairs]),
            "exact_decisions": sum(x == y for x, y in pairs),
            "both_localizable": len(joint),
            "exact_families": sum(u == v for u, v in joint),
            "exact_unions": sum(u == v for u, v in unions),
            "mean_jaccard": round(mean(len(u & v) / len(u | v) for u, v in unions), 6) if joint else None,
            "disputed": sorted(k for k in a if a[k] != b[k])}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("panel", type=Path)
    cli.add_argument("forms", type=Path, nargs=2)
    args = cli.parse_args()
    forms = [json.loads(f.read_text()) for f in args.forms]
    print(json.dumps(compare(*forms, panel=json.loads(args.panel.read_text())), indent=2, sort_keys=True))
