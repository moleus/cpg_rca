#!/usr/bin/env python3
"""Look at the bugs, check out their code, score a ranking of methods and check a pruning of the graph.

python3 dataset.py list|show|checkout|score|prune ...   (--help after a command shows its options)
"""

import argparse
import gzip
import json
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KS = (1, 3, 5, 10)


def load(path=HERE / "bugs.jsonl.gz"):
    with gzip.open(path, "rt", encoding="utf-8") as h:
        return {b["id"]: b for b in map(json.loads, h)}


def select(bugs, a):
    return [b for b in bugs.values()
            if (not a.split or b["split"] == a.split) and (not a.set or b["set"] == a.set) and (not a.hard or b["hard"])
            and (not a.with_observed or b["frame_methods"] + b["log_methods"] > 0)
            and (not a.starter or b["starter"]) and (not a.drop_seen or not b["seen_in_rule_design"])
            and (not a.project or b["project"] == a.project)]


def filtered(a):
    return bool(a.split or a.set or a.hard or a.with_observed or a.starter or a.drop_seen or a.project)


def one(bugs, key):
    if key not in bugs:
        sys.exit("unknown bug " + key)
    return bugs[key]


def method_id(bug, item):
    """'path:Class.method' or 'path:line' -> the key that is compared with the root cause."""
    item = str(item).strip()
    item = item[2:] if item.startswith("./") else item
    path, _, tail = item.rpartition(":")
    if tail.isdigit():
        inside = [t for t in bug["root_cause"] if t["path"] == path and t["start"] <= int(tail) <= t["end"]]
        if inside:
            return max(inside, key=lambda t: t["start"])["id"].lower()
    return item.lower()


def truth_ids(bug):
    return list(dict.fromkeys(t["id"].lower() for t in bug["root_cause"]))


def read_jsonl(path, field):
    out = {}
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        if line.strip():
            r = json.loads(line)
            if "id" not in r or field not in r:
                sys.exit("%s line %d: needs the fields id and %s" % (path, n, field))
            out[r["id"]] = r
    return out


def cmd_list(bugs, a):
    rows = sorted(select(bugs, a), key=lambda b: (b["project"], b["id"]))
    print("id\tsplit\tset\thard\tdistance\tmethods\tframes\tlogs")
    for b in rows[:a.limit or None]:
        print("\t".join(map(str, (b["id"], b["split"], b["set"], "yes" if b["hard"] else "no", "-" if b["distance"] is None else b["distance"],
                                  b["methods_total"], sum(len(t["frames"]) for t in b["observed"]["traces"]), len(b["observed"]["logs"])))))
    print("bugs: %d" % len(rows), file=sys.stderr)


def cmd_show(bugs, a):
    print(json.dumps(one(bugs, a.id), indent=1, ensure_ascii=False))


def cmd_checkout(bugs, a):
    b, out = one(bugs, a.id), Path(a.dir)
    if out.exists() and any(out.iterdir()):
        sys.exit(str(out) + " is not empty")
    out.mkdir(parents=True, exist_ok=True)

    def git(*args):
        subprocess.run(["git", "-C", str(out), *args], check=True)
    git("init", "-q")
    git("remote", "add", "origin", b["repo"])
    git("fetch", "-q", "--depth", "1", "origin", b["buggy_commit"])
    git("-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD")
    print("%s: %s at %s in %s" % (b["id"], b["repo"], b["buggy_commit"], out))


def score(bugs, predictions, keys):
    """Same definitions as eval/metrics.py of the prototype: AC@k, MRR, Recall@k."""
    total = {"mrr": 0.0, **{"ac@%d" % k: 0 for k in KS}, **{"recall@%d" % k: 0.0 for k in KS}}
    for key in keys:
        bug = bugs[key]
        truth = set(truth_ids(bug))
        ranked = list(dict.fromkeys(method_id(bug, x) for x in predictions.get(key, {}).get("ranked", [])))
        first = next((i for i, x in enumerate(ranked, 1) if x in truth), 0)
        total["mrr"] += 1 / first if first else 0
        for k in KS:
            found = len(truth & set(ranked[:k]))
            total["ac@%d" % k] += bool(found)
            total["recall@%d" % k] += found / len(truth)
    hits = {"ac@%d" % k: total["ac@%d" % k] for k in KS}
    return {k: v / len(keys) for k, v in total.items()}, hits


def cmd_score(bugs, a):
    predictions = read_jsonl(a.predictions, "ranked")
    keys = [b["id"] for b in select(bugs, a)] if filtered(a) else [k for k in predictions if k in bugs]
    if not keys:
        sys.exit("no bugs to score")
    mean, hits = score(bugs, predictions, keys)
    unknown = sum(k not in bugs for k in predictions)
    print("bugs: %d, with a prediction: %d, unknown ids in the file: %d" % (len(keys), sum(k in predictions for k in keys), unknown))
    for k in KS:
        print("AC@%-2d %.3f (%d bugs)   Recall@%-2d %.3f" % (k, mean["ac@%d" % k], hits["ac@%d" % k], k, mean["recall@%d" % k]))
    print("MRR   %.3f" % mean["mrr"])
    if a.their_json:
        data = {k: {"prediction": list(dict.fromkeys(method_id(bugs[k], x) for x in predictions.get(k, {}).get("ranked", []))),
                    "ground_truth": truth_ids(bugs[k])} for k in keys}
        Path(a.their_json).write_text(json.dumps(data))
        print("input for eval/metrics.py --input:", a.their_json)


def cmd_prune(bugs, a):
    kept = read_jsonl(a.kept, "kept")
    keys = [b["id"] for b in select(bugs, a)] if filtered(a) else [k for k in kept if k in bugs]
    keys, missing = [k for k in keys if k in kept], [k for k in keys if k not in kept]
    if not keys:
        sys.exit("no bugs to check")
    every = some = 0
    shares, lost = [], []
    for key in keys:
        bug, row = bugs[key], kept[key]
        have = {method_id(bug, x) for x in row["kept"]}
        truth = truth_ids(bug)
        every += all(t in have for t in truth)
        some += any(t in have for t in truth)
        if not all(t in have for t in truth):
            lost.append(key)
        shares.append(len(set(row["kept"])) / (row.get("total") or bug["methods_total"]))
    n = len(keys)
    print("bugs checked: %d, without a line in the file: %d" % (n, len(missing)))
    print("all root cause methods kept:          %d (%.1f%%)" % (every, 100 * every / n))
    print("at least one root cause method kept:  %d (%.1f%%)" % (some, 100 * some / n))
    print("share of methods kept: mean %.2f%%, median %.2f%%" % (100 * statistics.mean(shares), 100 * statistics.median(shares)))
    if lost:
        print("bugs that lost a root cause method (first %d): %s" % (min(20, len(lost)), " ".join(lost[:20])))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    filters = argparse.ArgumentParser(add_help=False)
    filters.add_argument("--split", choices=["dev", "test"])
    filters.add_argument("--set", choices=["dev7", "sealed", "fresh"])
    filters.add_argument("--hard", action="store_true", help="only bugs whose cause is not in the stack or in a logging method")
    filters.add_argument("--with-observed", action="store_true", help="only bugs where a frame or a log line was found in the code")
    filters.add_argument("--starter", action="store_true", help="only the bugs of starter.json")
    filters.add_argument("--drop-seen", action="store_true", help="without the bugs that were read while the rules were written")
    filters.add_argument("--project")
    x = sub.add_parser("list", parents=[filters])
    x.add_argument("--limit", type=int, default=0)
    sub.add_parser("show").add_argument("id")
    x = sub.add_parser("checkout")
    x.add_argument("id")
    x.add_argument("dir")
    x = sub.add_parser("score", parents=[filters])
    x.add_argument("predictions", help='JSON lines: {"id": "KNOX-297", "ranked": ["path:Class.method", "path:line", ...]}')
    x.add_argument("--their-json", help="also write the input file of eval/metrics.py")
    x = sub.add_parser("prune", parents=[filters])
    x.add_argument("kept", help='JSON lines: {"id": "KNOX-297", "kept": ["path:Class.method", ...], "total": 2235}')
    a = p.parse_args(argv)
    {"list": cmd_list, "show": cmd_show, "checkout": cmd_checkout, "score": cmd_score, "prune": cmd_prune}[a.command](load(), a)


if __name__ == "__main__":
    main()
