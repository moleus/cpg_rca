import re
from collections import defaultdict
from .archive import write
from .data import cohort, queries
from build import lines


def audit():
    reports = queries()
    seen = defaultdict(set)
    data = []
    for p in ["kafka", "zookeeper", "flink"]:
        for r in cohort(p):
            k = r["issue"]
            log = tuple(lines(reports[k]["description"] or ""))
            assert len(log) == int(r["log_lines"]) > 0
            normalized = tuple(
                " ".join(re.sub(r"\d+", "#", s.lower()).split()) for s in log
            )
            for tag, value in [
                ("raw", log),
                ("normalized", normalized),
                ("line", set(log)),
            ]:
                values = value if tag == "line" else [value]
                for v in values:
                    seen[tag, v].add(p)
            data.append((p, k, log, normalized))
    write(
        "signals",
        [
            dict(
                issue=k,
                project=p,
                exact_other=int(len(seen["raw", log]) > 1),
                normalized_other=int(len(seen["normalized", norm]) > 1),
                lines_other=sum(len(seen["line", s]) > 1 for s in log),
            )
            for p, k, log, norm in data
        ],
    )


if __name__ == "__main__":
    audit()
