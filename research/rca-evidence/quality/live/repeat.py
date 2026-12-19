"""Independently rerun the same four synthetic timing workloads. Compare queue/stack."""

from measure import project, TMP, write, read, grouped, DIR
from collections import Counter
import sys


def summary(rows):
    results = []
    for label, group in grouped(rows, "run").items():
        times = Counter(int(r["start_second"]) for r in group)
        positions = {
            int(r["start_order"]): (True, int(r["start_index"])) for r in group
        }
        positions.update(
            {int(r["end_order"]): (False, int(r["start_index"])) for r in group}
        )
        fifo = []
        lifo = []
        right_q = right_s = 0
        for seq in range(2 * len(group)):
            start, index = positions[seq]
            if start:
                fifo.append(index)
                lifo.append(index)
            else:
                right_q += int(fifo.pop(0) == index)
                right_s += int(lifo.pop() == index)
        assert not fifo and not lifo
        results.append(
            dict(
                run=label,
                n=len(group),
                fifo=right_q,
                lifo=right_s,
                ties=sum(n for n in times.values() if n > 1),
                ids=sum(int(r["has_id_after_projection"]) for r in group),
                errors=sum(int(r["raw_status"]) == 503 for r in group),
                visible=sum(int(r["status_after_projection"]) for r in group),
            )
        )
    return results


def run():
    data = []
    for j in range(1, 6):
        base = (TMP / "local") if j == 1 else (TMP / "local" / f"run{j}")
        for spec in ["1-steady", "6-steady", "12-steady", "12-burst"]:
            rows = project(base / (spec + ".jsonl"))
            data.extend(dict(trial=j, **r) for r in rows)
    write(DIR / "trials.csv", data)


def report():
    rows = read(DIR / "trials.csv")
    assert len(rows) == 3100
    assert [dict(trial="1", **r) for r in read(DIR / "paired.csv")] == rows[:620]
    stats = [r for group in grouped(rows, "trial").values() for r in summary(group)]
    for name, p in grouped(stats, "run").items():
        print(
            name,
            {
                k: sum(r[k] for r in p)
                for k in ["n", "fifo", "lifo", "ties", "ids", "errors", "visible"]
            },
            "FIFO each run",
            [r["fifo"] for r in p],
        )


if __name__ == "__main__":
    if "--run" in sys.argv:
        run()
    report()
