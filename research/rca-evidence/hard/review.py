"""Reproduce the stratified sample for a qualitative symptom check."""

from common_h import read, by
from hashlib import sha256


def draw():
    groups = by(
        [
            r
            for r in read("ledger.csv")
            if r["cohort"] == "hard" and r["split"] != "dev"
        ],
        "symptom",
    )
    for key, part in sorted(groups.items()):
        for r in sorted(
            part, key=lambda r: sha256(("review1/" + r["issue"]).encode()).hexdigest()
        )[:3]:
            yield r


if __name__ == "__main__":
    examples = list(draw())
    manual = read("review.csv")
    assert [r["issue"] for r in manual] == [r["issue"] for r in examples]
    assert all(r["symptom"] == s["symptom"] for r, s in zip(examples, manual))
    for k, g in by(manual, "rating").items():
        print(k, len(g))
