"""Reproduce the published prediction hashes before comparing with edited methods."""

import hashlib
import subprocess
import sys
from collections import defaultdict

import numpy as np
from threadpoolctl import threadpool_limits

from whole import choice, transfer
from .sixteenth_evaluate import independent
from .seventeenth_predict import FOLDER, MODELS, OUTPUTS, collect, receipt_files


def sealed(revision):
    commit = subprocess.check_output(["git", "rev-parse", revision + "^{commit}"]).decode().strip()
    assert revision == commit
    subprocess.run(["git", "merge-base", "--is-ancestor", commit, "HEAD"], check=True)
    for name in (*OUTPUTS, "eligibility", "root-counts", "graphs", "methods.tsv.xz", "source-content"):
        path = FOLDER / (name if name.endswith("xz") else name+".csv")
        old = subprocess.check_output(["git", "show", commit + ":research/graph-atlas/whole/results/seventeenth/" + path.name])
        assert hashlib.sha256(old).digest() == hashlib.sha256(path.read_bytes()).digest()
    data,vectors = collect(keep=True)
    receipt_files(data)
    return vectors


def summaries(cases):
    for group in ("primary", "unique", "outside"):
        subset = [r for r in cases if group == "primary" or r[group]]
        n = len(subset)
        need = (4 * n + 4) // 5
        for model in MODELS:
            wins = [(0 < r["initialized"] <= 10, 0 < r[model] <= 10) for r in subset]
            against_registered = [(0 < r["registered"] <= 10, 0 < r[model] <= 10) for r in subset]
            hits = sum(b for _, b in wins)
            yield dict(
                group=group, model=model, reports=n, repos=len({r["repo"] for r in subset}),
                need=need, hits=hits, gains=wins.count((False, True)), losses=wins.count((True, False)),
                from_registered=against_registered.count((False, True)),
                lost_registered=against_registered.count((True, False)),
                fraction=hits / n if n else "", reaches_threshold=int(hits >= need) if n else "",
            )


def evaluate(commit, output):
    # All prediction hashes must agree before reading the assessment files.
    with threadpool_limits(limits=1):
        vectors = sealed(commit)
    audit = transfer.indexed(FOLDER / "all-audit.csv")
    assert set(vectors) == {k for k, r in audit.items() if int(r["primary"])}
    targets = defaultdict(set)
    for r in choice.tsv(FOLDER / "targets.tsv.gz"):
        targets[r["issue"]].add(r["method"])
    cases, ranks = [], []
    for key, (names, scores) in vectors.items():
        ref = audit[key]
        y = choice.labels_for(names, targets[key])
        assert len(names) == int(ref["pool"]) and y.sum() == int(ref["mapped"])
        assert len(targets[key]) == int(ref["gold"])
        record = dict(issue=key, repo=ref["repo"])
        for c in ("unique", "outside", "gold", "retrieved", "declared_targets", "target_expr",
                  "mapped", "pool", "values_targets", "receiver_targets", "bothcall_targets"):
            record[c] = int(ref[c])
        for name, score in scores.items():
            pos = choice.place(score, y)
            assert pos == independent(names, targets[key], score)
            record[name] = pos
            if pos:
                best = score[y].max()
                ahead, tied = int(np.sum(score > best)), int(np.sum(score == best))
                assert ahead + tied == pos
            else:
                ahead = tied = ""
            ranks.append(dict(issue=key, model=name, ahead=ahead, tied=tied, rank=pos, top10=int(0 < pos <= 10)))
        assert record["initialized"] == int(ref["initialized"])
        cases.append(record)
    output.mkdir(exist_ok=True, parents=True)
    for name, data in (("cases", cases), ("ranks", ranks), ("summary", list(summaries(cases)))):
        choice.save(output / (name + ".csv"), data)


if __name__ == "__main__":
    from pathlib import Path
    evaluate(sys.argv[2], Path(sys.argv[3]))
