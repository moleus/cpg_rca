"""Recount J and N without running either experiment or loading private data."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

ORIGIN = "moleus/cpg_rca"
J = "917d77c4f2560f2e05ecb62642ae2f86cfce8710"
N = "0765ea569e57c85799311697af67cb9a792b2899"
B = "b5c2b1388d312e16b798d3a7bc7eb018d737c756"
PATHS = {J: "j-recall-generalization", N: "n-null-transfer", B: "b-recall"}
BASE = "BM25"
ARM = "CF_anchor_cap"
GAPS = ("pre_open_ms", "open_attach_ms", "attach_resolve_ms", "resolve_post_ms")
dt = datetime.fromisoformat


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def git(path, *args):
    return subprocess.check_output(["git", "-C", str(path), *args])


def history(path, repo, *targets):
    """Metadata only. No checkout, filters or hooks from project trees."""
    subprocess.run(["git", "init", "--bare", "-q", str(path)], check=True)
    git(path, "fetch", "-q", "--no-tags", "--filter=tree:0",
        "https://github.com/" + repo + ".git", *targets)
    return path


def file(path, revision, name):
    return git(path, "show", f"{revision}:experiments/2026-12-31/{PATHS[revision]}/{name}")


def rank(row, arm):
    ranks = list(map(int, row[arm].split()))
    check(len(ranks) == int(row["targets"]) and all(1 <= i <= 51 for i in ranks),
          "unexpected rank or denominator")
    return min(ranks)


def join_release(row, catalog):
    """The sum of four elapsed times constrains the pair, without any text."""
    a, b, c, d = (int(row[k]) for k in GAPS)
    check(a > 0 and b > 0 and c >= 0 and d > 0, "bad chronology")
    pairs = []
    for old, meta in catalog.items():
        start = dt(meta["published"])
        opened = start + timedelta(milliseconds=a)
        if opened.year != int(row["opened"]):
            continue
        end = start + timedelta(milliseconds=a+b+c+d)
        for new, other in catalog.items():
            if old.rsplit("/", 2)[0] == new.rsplit("/", 2)[0] and dt(other["published"]) == end:
                pairs.append((old, new, opened))
    check(len(pairs) == 1, "unresolved or ambiguous pair")
    return pairs[0]


def selection(rows):
    confirmed = [r for r in rows if r["cohort"] == "confirmed"]
    gains = [r for r in confirmed if rank(r, ARM) <= 10 < rank(r, BASE)]
    edited = [r for r in confirmed if int(r["edits"]) and
              (rank(r, BASE) > 50 or r["project"] == "IO")]
    control = min((r for r in rows if r["project"] == "IO" and int(r["edits"]) and
                   r["cohort"] == "proposal" and r["resolve_post_ms"]), key=lambda r: r["id"])
    picked = gains + edited
    check(len({r["id"] for r in picked}) == len(picked) == 4, "J sample changed")
    return confirmed, picked, control


def manifest(path):
    def data(rev, name):
        return json.loads(file(path, rev, name))

    for rev in J, N:
        check(git(path, "rev-parse", rev + "^{commit}").decode().strip() == rev, "wrong commit")
    sums = file(path, J, "SHA256SUMS").decode().splitlines()
    for entry in sums:
        expected, filename = entry.split()
        check(digest(file(path, J, filename)) == expected, "J content drift")
    rows = list(csv.DictReader(file(path, J, "results/paired.csv").decode().splitlines()))
    check(len({r["id"] for r in rows}) == len(rows), "J duplicate identifier")
    confirmed, picked, control = selection(rows)
    catalog = data(J, "results/releases.json")
    pairs = [join_release(r, catalog) for r in confirmed]
    summary = data(J, "results/summary.json")["confirmed"]
    counts = dict(Counter(r["project"] for r in confirmed))
    hits = {arm: {str(k): sum(rank(r, arm) <= k for r in confirmed) for k in (10, 50)}
            for arm in (BASE, ARM)}
    check(len(confirmed) == summary["n"] and
          all(v == summary["arms"][arm][k]["hits"] for arm in hits for k, v in hits[arm].items()),
          "J summary mismatch")
    j = dict(rows=len(confirmed), projects=counts, unambiguous_pair_joins=len(pairs),
             distinct_release_pairs=len({p[:2] for p in pairs}),
             proposals=len(rows)-len(confirmed), hits=hits,
             edited=sum(int(r["edits"]) > 0 for r in confirmed),
             targets=sum(int(r["targets"]) for r in confirmed),
             shared_misses_50=sum(min(rank(r, ARM), rank(r, BASE)) > 50 for r in confirmed),
             discordant_50=sum((rank(r, ARM) <= 50) != (rank(r, BASE) <= 50) for r in confirmed))

    seal = data(N, "seal.json")
    for filename, expected in seal["code"].items():
        check(digest(file(path, N, filename)) == expected, "N code drift")
    real = data(N, "results/real.json")
    diag = data(N, "results/audit.json")
    check(real["seal"] == seal["seal"], "N receipt mismatch")
    evaluated = {}
    for p, stages in real["exclusions_and_evaluated"].items():
        check(sum(stages.values()) == real["selection"][p]["predicted"], "N funnel mismatch")
        evaluated[p] = stages["evaluated"]
    total = sum(evaluated.values())
    top = next(x for x in real["M5"]["endpoints"] if x["k"] == 10)
    checks = data(N, "results/null_hits.json")["M5"]["10"]
    tail = sum(x >= top["G"] for x in checks)
    check(total == diag["reports"] == top["n"] == real["graphs"]["unique"], "N count mismatch")
    check(len(checks) == 399 and tail == top["tail"] and (tail+1)/400 == top["p"], "N null mismatch")
    per_project = real["M5"]["projects"]
    check({p: v["n"] for p, v in per_project.items()} == evaluated, "N project mismatch")
    score = {arm: sum(v[arm] for v in per_project.values()) for arm in "TDG"}
    check(all(score[k] == top[k] for k in score), "N score mismatch")
    n = dict(rows=total, projects=evaluated, M5_top10=score, tail=tail,
             draws=len(checks), p=top["p"], targets=real["M5"]["targets_total"])
    return dict(J=j, N=n), (confirmed, picked, control, catalog, diag)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, help="local Git database containing the public pins")
    parser.add_argument("--live", action="store_true", help="also read public primary sources")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        root = Path(temp)
        repo = args.repo or history(root / "pins", ORIGIN, "--depth=1", J, N, *([B] if args.live else []))
        output, samples = manifest(repo)
        if args.live:
            from live import run
            output.update(run(root, repo, *samples))
        print(json.dumps(output, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
