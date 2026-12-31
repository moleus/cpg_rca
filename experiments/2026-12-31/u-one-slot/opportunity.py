"""Descriptive analysis after outcome disclosure. Does not change a candidate."""
from collections import Counter
import json
from pathlib import Path
import sys

from cohort import ROOT, save
from score import verify, join_fork, label, read_checked

HERE = Path(__file__).parent


def main(output):
    if not __debug__:
        raise ValueError("Assertions required")
    seals = json.loads((HERE / "seals.json").read_bytes())
    indexes, predictions, _ = verify(ROOT / "frozen", seals["manifest_sha256"])
    extra = read_checked(ROOT / "fork.json", seals["fork_sha256"])
    join_fork(indexes, predictions, extra["predictions"])
    metrics = json.loads((HERE / "metrics.json").read_bytes())
    closures = read_checked(ROOT / "closures.json", metrics["closures_sha256"])
    summary = metrics["pooled"]["all"]
    counts = {a: Counter() for a in ("joern", "fork", "ast", "fullname", "class", "symbol")}
    n = both = same_target = misses = 0
    for key, row in predictions.items():
        pred = row["prediction"]
        if not pred:
            continue
        _, gold = label(row["project"], row["snapshot"], closures[key], indexes[row["snapshot"]])
        if not gold:
            continue
        n += 1
        if set(pred["pools"]["text"]) & gold["labels"]:
            continue
        misses += 1
        visible = {}
        for arm, bins in counts.items():
            offers = pred["offers"][arm]
            visible[arm] = set(offers) & gold["labels"]
            first = next((i for i, method in enumerate(offers, 1) if method in gold["labels"]), None)
            category = ("no_neighbor" if not offers else "unreachable" if first is None
                        else "1" if first == 1 else "2-5" if first <= 5
                        else "6-10" if first <= 10 else "11-50" if first <= 50 else "51+")
            bins[category] += 1
        both += bool(visible["joern"] and visible["fork"])
        same_target += bool(visible["joern"] & visible["fork"])
    assert n == summary["reports"] and misses == n - summary["arms"]["text"]["hits"]
    for arm, bins in counts.items():
        assert bins["1"] == summary["arms"][arm]["gains"]
        assert misses - bins["no_neighbor"] - bins["unreachable"] == (
            summary["arms"][arm]["misses_with_reachable_target"])
    save(Path(output), dict(misses=misses, first_target_in_offer_order=counts,
                            joern_and_fork_visible=both, joern_and_fork_share_target=same_target))


if __name__ == "__main__":
    main(sys.argv[1])
