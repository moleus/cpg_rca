"""Ticket and repository cluster sensitivity. No fitted parameters."""

from common import ROOT, read, write, grouped
from statistics_paired import stats


def run():
    data = read(ROOT / "jira/ranks.csv")
    g = grouped(read(ROOT / "jira/votes.csv"), "view")
    results = []

    def add(label, rows, a, b, cut=10):
        for level, strata in [("issue", "repo"), ("repo", "split")]:
            results.append(
                dict(
                    experiment=label,
                    unit=level,
                    **stats(rows, a, b, cut, level, strata),
                )
            )

    for removed in [
        "first",
        "uncapped",
        "plus_frame",
        "plus_throw",
        "diagnostic",
        "minimal",
        "frame_files",
        "sham",
    ]:
        add("input", data, "selected", removed)
    add("input", data, "selected", "diagnostic", 1)
    for tag in ["selected", "diagnostic"]:
        for a, b in [("bm25", "caller"), ("anchor", "caller"), ("nearest", "flow")]:
            add(tag, g[tag], a, b)
    write(ROOT / "jira_stats.csv", results)


if __name__ == "__main__":
    run()
