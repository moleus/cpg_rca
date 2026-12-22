"""Cross-check report-level gains and losses and use repositories as sign-flip blocks."""
import csv
import sys
from collections import Counter
from pathlib import Path

from fit_audit import ROOT, sign, table

HISTORY = "ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth".split()
H = HISTORY + ["twentieth"]
ALL = H + ["twentyfirst"]
D = Path("results")


def test(label, group, baseline, arm, rows, expected):
    def hit(r, model):
        return int(0 < int(r[model]) <= 10)

    delta, wins, losses = Counter(), [], []
    for r in rows:
        d = hit(r, arm) - hit(r, baseline)
        delta[r["repo"]] += d
        if d:
            (wins if d > 0 else losses).append(r["issue"])
    n = len(rows)
    base = sum(hit(r, baseline) for r in rows)
    top = sum(hit(r, arm) for r in rows)
    for name, count in ((baseline, base), (arm, top), (arm + "_gain", len(wins)),
                        (arm + "_loss", len(losses))):
        assert count == int(expected[name]), (label, group, name)
    assert n == int(expected.get("n") or expected["reports"])
    assert top - base == sum(delta.values())
    leave = [top - base - d for d in delta.values()]
    return dict(experiment=label, group=group, reports=n, repositories=len(delta),
                baseline=baseline, arm=arm, before=base, after=top,
                gain=len(wins), loss=len(losses), up=sum(x > 0 for x in delta.values()),
                down=sum(x < 0 for x in delta.values()), p_repository=sign(delta),
                omit_min_net=min(leave), omit_max_net=max(leave),
                gained=" ".join(sorted(wins)), lost=" ".join(sorted(losses)))


def panels():
    past = {(r["wave"], r["issue"]): r for r in table(D / "writer-opportunities.csv")}
    latest = {r["issue"]: r for r in table(D / "twentyfirst-target-reports.csv")}
    contracts = {(r["wave"], r["issue"]): r for r in table(D / "service-contracts.csv")}
    ops = {}
    hist = {}
    for w in ALL:
        for r in table(ROOT / "operations46" / f"{w}-reports.csv"):
            k = w, r["issue"]
            assert k not in ops and contracts[k]["repo"] == r["repo"]
            ops[k] = r
        if w in H:
            for r in table(ROOT / "changes44" / f"{w}-paired.csv"):
                k = w, r["issue"]
                assert k not in hist and r["wave"] == w
                for c in ("repo", "registered", "labels"):
                    assert r[c] == ops[k][c]
                hist[k] = r
    assert len(hist) == 267 and len(ops) == 445
    assert sum(int(r["labels"]) for r in hist.values()) == 1138
    assert sum(int(r["labels"]) for r in ops.values()) == 1687
    for s in table(D / "changes44-summary.csv"):
        tag, g = s["cohort"], s["group"]
        rows = [r for k, r in hist.items() if (k[0] in HISTORY) == (tag == "history")
                and (g == "all" or int(past[k]["difficult"]))
                and (g != "separate_difficult" or int(past[k]["separate"]))]
        for base in ("registered", "distant"):
            for name in ("archive", "rotated", "activity"):
                yield test("44", tag + "_" + g, base, base + "_" + name, rows, s)
    for s in table(D / "operations46-summary.csv"):
        group, contract = s["group"], s["contracts"]
        rows = []
        for k, r in ops.items():
            w, issue = k
            groups = {"all", w if w not in HISTORY else "history"}
            if w in HISTORY and int(past[k]["difficult"]):
                groups.add("difficult")
                x = past[k]
                if int(x["separate"]):
                    groups.add("separate")
                if not int(x["list_path_bound"]):
                    groups.add("uncovered")
                unique, = [v for c, v in (("both_channels", "both"), ("only_receiver", "receiver"),
                                            ("only_writer", "writer"), ("neither", "neither")) if int(x[c])]
                groups.add(unique)
            if w == "twentyfirst":
                if int(latest[issue]["primary"]):
                    groups.add("primary")
                if int(latest[issue]["audited"]):
                    groups.add("newSeparate")
            if group in groups and contract in {"total", "schema" if int(contracts[k]["total"]) else "none"}:
                rows.append(r)
        for arm in ("operation", "literal", "object", "rotate", "bounded"):
            yield test("46", group + "_" + contract, "registered", arm, rows, s)


if __name__ == "__main__":
    assert __debug__
    data = list(panels())
    writer = csv.DictWriter(sys.stdout, fieldnames=data[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
