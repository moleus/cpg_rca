"""Audit the two real site controls against the exact compiler graph, including multiplicity."""

from . import alternative_run as ar
from .alternative_original import receipt
from .alternative_sites import RESULT, classify, csvout, read, reconcile


def main():
    examples = []
    for wave, issue, stem, caller, wanted in (
        (
            "original",
            "FLINK-15308",
            "CliFrontend",
            "main",
            [(968, "parseParameters", 1, 968), (968, "runSecured", 1, 967)],
        ),
        (
            "fourteenth",
            "DRILL-1058",
            "ImplCreator",
            "visitOp",
            [
                (59, "getChildren", 1, 59),
                (62, "getChildren", 3, 62),
                (62, "getBatch", 1, 62),
            ],
        ),
    ):
        d = read(ar.out / wave, issue)
        if wave == "fourteenth":
            reconcile(d, read(ar.out / "syntax" / wave, issue))
            csvout(RESULT / "control-graph.csv", [receipt(wave, d)])
        detail, roots = classify(issue, ar.pairs(wave == "original")[issue], d, True)
        unique = set()
        for line, callee, count, start in wanted:
            [r] = [
                x
                for x in detail
                if (x["stem"], x["caller"], x["line"], x["callee"])
                == (stem, caller, line, callee)
            ]
            assert r["count"] == count and r["exact"] == 1
            node = int(r["nodes"])
            assert node in roots and node not in unique
            unique.add(node)
            [site] = [s for s in d["calls"] if s[-1] == node]
            assert site[2:5] == [callee, start, line]
            examples.append(
                {
                    "issue": issue,
                    "owner": d["owners"][str(site[1])][0],
                    "reported": line,
                    "callee": callee,
                    "count": count,
                    "ordinal": site[0],
                    "start": site[3],
                    "selector": site[4],
                    "node": node,
                    "kind": r["kind"],
                }
            )
    csvout(RESULT / "real-controls.csv", examples)
    print("verified five distinct graph call sites across two controls")


if __name__ == "__main__":
    main()
