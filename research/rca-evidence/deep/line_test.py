"""Specified combined transfer test. Run in deep/ after both cohorts have results."""

from inputs import read
from compare import hit, paired

rows = [r for r in read("local_lines.csv") if r["split"] == "test"] + read(
    "fresh/local_lines.csv"
)
assert len(rows) == len({r["issue"] for r in rows}) == 2060
for sample in (rows, [r for r in rows if not int(r["edited_log"])]):
    print("n", len(sample), "reachable", sum(int(r["reachable"]) > 0 for r in sample))
    for k in (
        "flow",
        "previous",
        "near",
        "value",
        "guard",
        "any_syntax",
        "exit",
        "caught",
        "state",
    ):
        print(
            k,
            "Top3",
            sum(hit(r, k, 3) for r in sample),
            "vs previous, wins losses p",
            paired(sample, k, "previous", 3),
        )
