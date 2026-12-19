"""Audit-only: names of edited methods in the actual streams; never used to predict."""

from common_a import HARD, TEMP, read, write, indexed, cases
from risk import diff, hit
from intake import VIEWS
import gzip, json, numpy as np, sys


def labels():
    with gzip.open(HARD / "targets.jsonl.gz") as f:
        truth = indexed(map(json.loads, f))
    texts = json.loads((TEMP / "intake.json").read_bytes())
    out = []
    for k, r in sorted(cases().items()):
        methods = [
            (p.rsplit("/", 1)[1 if "/" in p else 0][:-5], m)
            for p, b, l, h, m, flag in truth[k]["methods"]
            if flag
        ]
        rec = dict(
            issue=k,
            repo=r["repo"],
            stable=r["unmodified"],
            old_exclusion=1 - int(r["no_token"]),
        )
        for view in ["logs", "add_headers", "add_jvm", "diag"]:
            tokens = texts[k][VIEWS.index(view)].split()
            words = set(tokens)
            adjacent = set(zip(tokens, tokens[1:]))
            rec[view + "_method"] = int(any(m in words for p, m in methods))
            rec[view + "_long"] = int(
                any(m in words and len(m) >= 5 for p, m in methods)
            )
            rec[view + "_file"] = int(any(p in words for p, m in methods))
            rec[view + "_pair"] = int(any((p, m) in adjacent for p, m in methods))
        out.append(rec)
    write("name_audit.csv", out)


def report():
    meta = indexed(read("casebook.csv"))
    data = read("name_audit.csv")
    out = []
    for name, pred in [
        ("all", lambda r: True),
        ("clean", lambda r: True),
        ("stable", lambda r: int(r["stable"])),
        ("without_pair", lambda r: not int(r["add_jvm_pair"])),
        ("without_long", lambda r: not int(r["add_jvm_long"])),
        ("without_name", lambda r: not int(r["add_jvm_method"])),
        (
            "without_name_or_file",
            lambda r: not int(r["add_jvm_method"]) and not int(r["add_jvm_file"]),
        ),
        (
            "stable_without_name_or_file",
            lambda r: (
                int(r["stable"])
                and not int(r["add_jvm_method"])
                and not int(r["add_jvm_file"])
            ),
        ),
        (
            "strict_stable_without_name_or_file",
            lambda r: (
                int(r["stable"])
                and not int(r["add_jvm_method"])
                and not int(r["add_jvm_file"])
                and int(meta[r["issue"]]["strict_clean"])
            ),
        ),
    ]:
        rr = [
            meta[r["issue"]]
            for r in data
            if (name == "all" or int(meta[r["issue"]]["hard_clean"])) and pred(r)
        ]
        repos = np.array([r["repo"] for r in rr])
        for before, after in [
            ("text", "calls"),
            ("calls", "headers"),
            ("headers", "graph"),
            ("jvm", "graph"),
            ("graph", "fusion"),
            ("graph", "gate"),
        ]:
            a, b = (np.array([hit(r, k) for r in rr]) for k in [before, after])
            out.append(
                dict(
                    group=name,
                    before=before,
                    after=after,
                    base=sum(a),
                    new=sum(b),
                    **diff(b - a, repos),
                )
            )
    write("name_effect.csv", out)


if __name__ == "__main__":
    if "--build" in sys.argv:
        labels()
    report()
