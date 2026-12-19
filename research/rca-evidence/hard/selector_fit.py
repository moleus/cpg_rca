"""Fit a small method selector per input stratum. Never select by test hit or by patch kind."""

from common_h import indexed, read, by, write
from ledger import hit

SIMPLE = "diag logs throw priority ensemble".split()
TRAINED = "locations calls_rank full".split()


def run():
    data = [r for r in read("ledger.csv") if r["section"] == "scored"]
    tags = indexed(read("labels_v2.csv"))
    rows = {r["issue"]: dict(issue=r["issue"]) for r in data}
    details = []
    for r in data:
        r["symptom_v2"] = tags[r["issue"]]["symptom_v2"]
    dev = [r for r in data if r["split"] == "dev" and r["cohort"] == "hard"]
    assert len(dev) == 610
    for group in ("symptom", "symptom_v2", "binding", "signal"):
        train = by(dev, group)
        for tag, candidates in [("simple", SIMPLE), ("trained", TRAINED)]:
            for label, part in sorted(by(data, group).items()):
                group_dev = train.get(label, [])
                counts = [sum(hit(r, key) for r in group_dev) for key in candidates]
                # Fixed default on sparse groups and deterministic first winner on ties.
                choice = (
                    candidates[counts.index(max(counts))]
                    if len(group_dev) >= 20
                    else candidates[0]
                )
                out = tag + "_" + group
                for r in part:
                    rows[r["issue"]][out] = r[choice]
                    rows[r["issue"]][out + "_choice"] = choice
                test = [
                    r for r in part if r["split"] != "dev" and r["cohort"] == "hard"
                ]
                details.append(
                    dict(
                        panel=tag,
                        stratum=group,
                        label=label,
                        n_dev=len(group_dev),
                        options="|".join(candidates),
                        dev_hits="|".join(map(str, counts)),
                        choice=choice,
                        n_test=len(test),
                        default_hits=sum(hit(r, candidates[0]) for r in test),
                        hits=sum(hit(r, choice) for r in test),
                    )
                )
    write("selector.csv", rows.values())
    write("decisions.csv", details)


if __name__ == "__main__":
    run()
