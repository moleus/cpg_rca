"""Recount the pinned sealed ranks. Reads Git objects only. Never exports cases."""
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PIN = "4b5f19ba00faaa4528dde07045dc49c01e317493"
FREEZE = "ae2a28d18a5cef8551cb1f0cd1a632c2a7f82537"
RANKS = {
    "beyond": ("flat", "full", "turn"),
    "prose": ("flattext", "fulltext"),
    "control": ("shuffled", "shufflefile"),
}
PAIRS = [
    ("flat", "full"), ("flat", "turn"), ("flattext", "fulltext"),
    ("full", "turn"), ("flat", "shuffled"), ("flat", "shufflefile"),
    ("shufflefile", "full"),
]
FAMILY = {"activemq": "activemq+artemis", "artemis": "activemq+artemis",
          "jackrabbit": "jackrabbit+oak", "oak": "jackrabbit+oak"}
DRAWS = 4000
SEED = 0


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_inputs():
    manifest = json.loads((HERE / "inputs.json").read_text())
    data = {}
    for name, info in manifest.items():
        ref = info["commit"]
        require(ref in (FREEZE, PIN), "Unexpected revision")
        raw = subprocess.check_output(
            ["git", "-C", str(HERE), "show", f"{ref}:research/scale/{name}"])
        require(len(raw) == info["bytes"] and hashlib.sha256(raw).hexdigest() == info["sha256"],
                "Unexpected input " + name)
        data[name] = (gzip.decompress(raw) if name.endswith(".gz") else raw).decode("utf-8")
    jobs = json.loads(data["TRAIN.json"])["jobs"]
    for job, variants in RANKS.items():
        options = jobs[job]["extra"].split()
        require("--beyond" in options and "--pool" not in options, "Pool override")
        require(set(variants) - {"turn"} <= set(jobs[job]["variants"]), "Variants")
    return data


def unpack(data):
    projects = json.loads(data["projects.json"])
    atlas = {k for p in projects["atlas"].values() for k in p.get("only", [])}
    project, ranks = {}, defaultdict(dict)
    for job, wanted in RANKS.items():
        table = csv.DictReader(io.StringIO(data[f"results/ranks-sealed-{job}.csv.gz"]))
        for row in table:
            case, name, arm = row["case"], row["project"], row["variant"]
            if arm not in wanted:
                continue
            require(project.setdefault(case, name) == name and case not in ranks[arm],
                    "Ambiguous project or duplicate rank")
            rank = int(row["rank"]) if row["rank"] else None
            require(rank is None or 0 < rank < 10**6, "Invalid rank")
            ranks[arm][case] = rank
    all_cases = set(project)
    require(len(all_cases) == 3824 and not atlas & all_cases, "Sealed or atlas scope")
    require(set(project.values()) == set(projects["sealed"]), "Project coverage")
    require(set(ranks) == set().union(*RANKS.values()), "Missing arm")
    for arm, scores in ranks.items():
        require(arm == "turn" or set(scores) == all_cases, "Incomplete rank table")
    absent = {c for c in all_cases if ranks["flat"][c] is None}
    for scores in ranks.values():
        require({c for c in all_cases if scores.get(c) is None} == absent, "Pool mismatch")

    chunks = [data[f"LLM_CASES{s}.txt"].split() for s in ("", "_2", "_3")]
    require(list(map(len, chunks)) == [600, 600, 1475], "Wrong sample sizes")
    ordered = sum(chunks, [])
    seen = set(ordered)
    edits = {}
    for row in csv.DictReader(io.StringIO(data["results/edits-sealed.csv"])):
        key = row["key"]
        require(key not in edits and row["observation_changed"] in ("0", "1"), "Bad edit key or flag")
        edits[key] = (int(row["edits"]), int(row["observation_changed"]))
    require(len(seen) == len(ordered) and seen == set(edits) and seen <= all_cases,
            "Case lists do not partition the edits table")
    require(seen <= set(ranks["turn"]) and len(all_cases - set(ranks["turn"])) == 11,
            "Unexpected missing turn rows")
    # Recreate sample.py's round-robin order conditional on the published membership.
    per_project = defaultdict(list)
    for case in sorted(seen):
        per_project[project[case]].append(case)
    rng = np.random.default_rng(20261224)
    queues = [list(rng.permutation(per_project[p])) for p in sorted(per_project)]
    replay = []
    while any(queues):
        replay.extend(q.pop() for q in queues if q)
    require(replay == ordered, "Sample order mismatch")
    changed = {k for k, (_, flag) in edits.items() if flag}
    no_edit = {k for k, (count, _) in edits.items() if count == 0}
    require(not no_edit & changed and len(changed) == 249, "Edit status mismatch")
    scopes = {"hard": all_cases, "seen": seen, "unseen": all_cases - seen,
              "signature_same": seen - changed, "signature_changed": changed,
              "no_description_edits": no_edit}
    return project, ranks, scopes


def exact_p(w, l):
    """Two-sided conditional binomial test at 1/2, including no discordance."""
    n = w + l
    return min(1., 2 * sum(math.comb(n, k) for k in range(min(w, l) + 1)) / 2**n)


def sign_p(totals):
    """Exact two-sided cluster sign randomization, conditional on absolute totals."""
    mass = Counter({0: 1})
    for t in totals:
        new = Counter()
        for x, count in mass.items():
            new[x + int(t)] += count
            new[x - int(t)] += count
        mass = new
    return sum(v for x, v in mass.items() if abs(x) >= abs(sum(totals))) / 2**len(totals)


def clusters(delta, groups):
    names, ids = np.unique(groups, return_inverse=True)
    n = np.bincount(ids)
    sums = np.bincount(ids, weights=delta).astype(int)
    idx = np.random.default_rng(SEED).integers(0, len(names), (DRAWS, len(names)))
    ratios = sums[idx].sum(1) / n[idx].sum(1)
    lo, hi = np.quantile(ratios, [.025, .975])
    loo = (sums.sum() - sums) / (n.sum() - n)
    return dict(groups=len(names), better=int((sums > 0).sum()), worse=int((sums < 0).sum()),
                low_pp=100 * lo, high_pp=100 * hi, sign_p=sign_p(sums),
                macro_pp=100 * np.mean(sums / n), omit_min_pp=100 * min(loo),
                omit_max_pp=100 * max(loo))


def estimate(delta, projects):
    row = dict(net=int(delta.sum()), pp=100 * delta.mean())
    for name, labels in (("project", projects), ("family", [FAMILY.get(p, p) for p in projects])):
        row.update({name + "_" + k: v for k, v in clusters(delta, labels).items()})
    return row


def paired(a, b):
    d = b.astype(int) - a.astype(int)
    w, l = int((d > 0).sum()), int((d < 0).sum())
    return dict(base_hits=int(a.sum()), other_hits=int(b.sum()), both_hits=int((a & b).sum()),
                wins=w, losses=l, paired_p=exact_p(w, l)), d


def audit(project, ranks, scopes):
    pairs, bridge, by_project, joint = [], [], [], []
    for scope, cases in scopes.items():
        keys = sorted(cases)
        projects = np.array([project[c] for c in keys])
        hit = {v: np.array([(r.get(c) or math.inf) <= 10 for c in keys]) for v, r in ranks.items()}
        absent = np.array([ranks["flat"][c] is None for c in keys])
        diff = {}
        for a, b in PAIRS:
            stats, d = paired(hit[a], hit[b])
            if a in ("flat", "flattext"):
                diff[b] = d
            missing = sum(c not in ranks[a] or c not in ranks[b] for c in keys)
            deep = int((~absent & ~hit[a] & ~hit[b]).sum())
            require(sum(stats[x] for x in ("both_hits", "wins", "losses")) +
                    int(absent.sum()) + deep == len(keys), "Inconsistent partition")
            pairs.append(dict(scope=scope, base=a, other=b, n=len(keys), **stats,
                              missing_rows=missing, both_blank=int(absent.sum()) - missing,
                              both_rank_gt10=deep, **estimate(d, projects)))
        # Difference of paired differences. Preserve the same case in every arm.
        for term, vector in [
            ("turn_minus_full", diff["turn"] - diff["full"]),
            ("full_increment_without_minus_with_prose", diff["full"] - diff["fulltext"]),
            ("reported_gap", diff["turn"] - diff["fulltext"]),
        ]:
            bridge.append(dict(scope=scope, term=term, n=len(keys), **estimate(vector, projects)))
        for x in (-1, 0, 1):
            for y in (-1, 0, 1):
                joint.append(dict(scope=scope, turn_minus_flat=x, fulltext_minus_flattext=y,
                                  count=int(((diff["turn"] == x) & (diff["fulltext"] == y)).sum())))
        if scope in ("seen", "unseen"):
            for p in np.unique(projects):
                subset = projects == p
                row = dict(scope=scope, project=str(p), family=FAMILY.get(p, str(p)),
                           n=int(subset.sum()), absent=int(absent[subset].sum()))
                for v in ("flat", "full", "turn", "flattext", "fulltext"):
                    row[v] = int(hit[v][subset].sum())
                for v in ("full", "turn", "fulltext"):
                    row[v + "_wins"] = int((diff[v][subset] > 0).sum())
                    row[v + "_losses"] = int((diff[v][subset] < 0).sum())
                by_project.append(row)
    return {"pairs.csv": pairs, "gap.csv": bridge, "projects.csv": by_project, "joint.csv": joint}


def encode(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: format(v, ".10g") if isinstance(v, float) else v for k, v in row.items()})
    return buf.getvalue().encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare regenerated CSVs byte-for-byte")
    args = parser.parse_args()
    outputs = audit(*unpack(read_inputs()))
    for name, rows in outputs.items():
        data = encode(rows)
        if args.check:
            require((HERE / name).read_bytes() == data, "Different result " + name)
        else:
            (HERE / name).write_bytes(data)
        print(hashlib.sha256(data).hexdigest(), name)
    for row in outputs["pairs.csv"]:
        if row["scope"] in ("hard", "seen") and row["base"] in ("flat", "flattext"):
            print("{scope} {other}-{base} n={n} {base_hits}->{other_hits} +{wins}/-{losses} "
                  "{pp:+.3f} pp [{project_low_pp:+.3f}, {project_high_pp:+.3f}]".format(**row))


if __name__ == "__main__":
    main()
