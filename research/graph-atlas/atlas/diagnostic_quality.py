"""Paired sensitivity to observation loss. Counts are on selected reports only."""
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path
from .diagnostic_tables import DEFAULT, GROUPS, read, write

VIEWS = ("available", "no_frames", "no_headers", "no_extra", "no_logs",
         "logs_only", "unlocated", "first", "short")
CHANNELS = ("logs","headers","frames","extra")


def sign_flip(changes):
    # All rows within a repository receive the same sign. Ignore zero differences.
    counts = Counter({0:1})
    for change in changes:
        if not change:
            continue
        nxt = Counter()
        for value,n in counts.items():
            nxt[value + change] += n
            nxt[value - change] += n
        counts = nxt
    edge = abs(sum(changes))
    return Fraction(sum(n for v,n in counts.items() if abs(v) >= edge), sum(counts.values()))


def holm(p):
    adjusted = {}
    limit = Fraction(0)
    for i,k in enumerate(sorted(p, key=p.get)):
        limit = max(limit, p[k]*(len(p)-i))
        adjusted[k] = min(Fraction(1), limit)
    return adjusted


def summary(group, rows):
    cases = {(c["wave"],c["issue"]): c for c in read(DEFAULT / group / "cases.csv")}
    original = {(c["wave"],c["issue"]): c for c in read(DEFAULT / group / "ranks.csv")
                if c["arm"] == "union"}
    data = {(r["wave"],r["issue"],r["view"]): r for r in rows}
    assert len(data) == len(rows) == len(cases)*len(VIEWS)
    totals, p = [], {}
    for view in VIEWS:
        part, diff = [], Counter()
        gain = loss = 0
        for key, c in cases.items():
            before, r = data[*key,"available"], data[*key,view]
            assert before["score_sha256"] == original[key]["score_sha256"]
            assert before["rank"] == original[key]["rank"]
            assert r["repo"] == c["repo"] and r["pool"] == c["pool"]
            assert int(r["rank"]) == int(r["ahead"]) + int(r["tied"])
            assert int(r["hit"]) == (0 < int(r["rank"]) <= 10)
            assert int(r["screen"]) == any(int(r[k]) for k in ("field","clause","dispatch"))
            if not (int(r["tier1"])+int(r["tier2"])):
                assert r["score_sha256"] == c["base_sha256"] and r["rank"] == c["base_rank"]
            if r["mode"] == "reuse":
                src = data[*key,r["reuse"]]
                assert src["score_sha256"] == r["score_sha256"] and src["sites"] == r["sites"]
            if view.startswith("no_"):
                assert r[view[3:]] == "0"
            if view == "first":
                assert all(int(r[k]) <= 1 for k in CHANNELS)
            if view == "short":
                assert int(r["frames"]) <= 5 and int(r["max_chars"]) <= 128
            delta = int(r["screen"])-int(before["screen"])
            gain += delta > 0
            loss += delta < 0
            diff[c["repo"]] += delta
            part.append(r)
        tot = lambda col: sum(int(c[col]) for c in part)
        if view != "available" and group == "transfer":
            p[view] = sign_flip(list(diff.values()))
        totals.append(dict(view=view, n=len(part), repos=len(diff), screen=tot("screen"),
                           gained=gain, lost=loss, delta_pp=round(100*(gain-loss)/len(part),4),
                           changed_repos=sum(bool(x) for x in diff.values()),
                           field=tot("field"), dispatch=tot("dispatch"), clause=tot("clause"),
                           compiled=sum(r["mode"]=="compiled" for r in part),
                           reuse=sum(r["mode"]=="reuse" for r in part),
                           failed=sum(r["mode"]=="failed" for r in part),
                           promoted=sum(int(r["tier1"])+int(r["tier2"])>0 for r in part),
                           top1=sum(r["rank"]=="1" for r in part), top10=tot("hit"),
                           p_raw="", p_holm=""))
    corrected = holm(p)
    for row in totals:
        view = row["view"]
        if view in p:
            row.update(p_raw=float(p[view]), p_holm=float(corrected[view]))
    return totals


def sizes(rows):
    full = [r for r in rows if r["view"] == "available"]
    out = []
    for channel in CHANNELS:
        values = sorted(int(r[channel]) for r in full)
        n = len(values)
        out.append(dict(channel=channel, reports=n, absent=values.count(0), one=values.count(1),
                        median=(values[(n-1)//2]+values[n//2])/2, total=sum(values), maximum=max(values)))
    return out


if __name__ == "__main__":
    assert __debug__
    folder = Path(sys.argv[1]) if len(sys.argv)>1 else DEFAULT / "quality"
    for group in sys.argv[2:] or GROUPS:
        rows = read(folder / (group + ".csv"))
        for name, result in (("summary",summary(group,rows)), ("channels",sizes(rows))):
            path = folder / (group + "-" + name + ".csv")
            if len(sys.argv) > 1:
                write(path, result)
            assert read(path) == [{k:str(v) for k,v in r.items()} for r in result]
        print(group, len(rows), "paired observations verified")
