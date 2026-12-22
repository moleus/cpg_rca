"""Audit path promotions by editor-visible evidence, keeping report and edit counts separate."""
from collections import Counter, defaultdict
from math import comb, sqrt
from pathlib import Path
from whole.fit_audit import ROOT, indexed, table, save

OUT = ROOT / "reach52"
WAVES = ("twentieth", "twentyfirst")


def paired_p(w, l):
    n = w + l
    return min(1., 2 * sum(comb(n, k) for k in range(min(w, l) + 1)) / 2**n)


def by_repo(differences):
    # Sign flip all outcomes of each repository together. Count the two-sided tail.
    freq = Counter({0: 1})
    for x in differences:
        if not x:
            continue
        new = Counter()
        for v, count in freq.items():
            new[v + x] += count
            new[v - x] += count
        freq = new
    return sum(c for v, c in freq.items() if abs(v) >= abs(sum(differences))) / freq.total()


def hit(value):
    return 0 < int(value) <= 10


def audit():
    reports = indexed(table(OUT / "reports.csv"))
    edits = defaultdict(list)
    for e in table(OUT / "edits.csv"):
        edits[e["issue"]].append(e)
    assert len(reports) == 217 and sum(map(len, edits.values())) == 660
    detail, summaries, channels = [], [], []
    for wave in WAVES:
        graphs = indexed([x for x in table(ROOT / wave / "graphs.csv") if x["view"] == "all"])
        assert set(graphs) == {k for k, r in reports.items() if r["wave"] == wave}
        evidence = indexed(table(Path("results") / f"{wave}-observations.csv"))
        assert evidence.keys() == graphs.keys()
        for issue, g in graphs.items():
            r = reports[issue]
            assert len(edits[issue]) == int(r["mapped"])
            obs = evidence[issue]
            assert obs["repo"] == r["repo"] and obs["dataset"] == wave
            log, frame = (int(g[k] or 0) for k in ("logs", "frameCalls"))
            if not (log or frame):
                assert all(int(e["dataDepth"]) == -1 for e in edits[issue])
            channels.append(dict(wave=wave, issue=issue, repo=r["repo"],
                                 channel=("neither", "logs", "frames", "both")[bool(log) + 2 * bool(frame)],
                                 **{k: int(obs[k]) for k in ("lines", "distinct_lines", "full_dates", "repeated_threads",
                                                         "timed_ids", "repeated_ids")},
                                 logKeys=int(g["anchors"]), stackKeys=int(g["stack"]),
                                 logMatches=int(g["logMethods"]), frameMatches=int(g["frameMethods"]),
                                 logCalls=log, frameCalls=frame, mapped=len(edits[issue]),
                                 reached=sum(int(e["dataDepth"]) > 0 for e in edits[issue]),
                                 needsVariables=sum(int(e["needsVariables"]) for e in edits[issue]),
                                 **{a: int(hit(r[a])) for a in ("registered", "reachable", "reachableOnly")}))
    for s in table(OUT / "summary.csv"):
        if s["group"] != "all":
            continue
        w, a = s["wave"], s["arm"]
        changes, wins, losses = Counter(), [], []
        for issue, r in reports.items():
            if w not in ("combined", r["wave"]):
                continue
            delta = int(hit(r[a])) - int(hit(r["registered"]))
            changes[r["repo"]] += delta
            if not delta:
                continue
            # For a loss use the original successful edit(s), for a gain the new successes.
            arm = a.removesuffix("Only") if delta > 0 else "registered"
            def qualifies(e):
                if delta < 0 or a == arm:
                    return True
                if arm == "call":
                    return int(e["callDepth"]) > 0
                d = int(e["dataDepth"])
                return d > 0 and (arm != "short" or d <= 24)

            contributors = [e for e in edits[issue] if hit(e[arm]) and qualifies(e)]
            needed = [e for e in contributors if int(e["needsVariables"])]
            assert contributors and min(int(e[arm]) for e in contributors) == int(r[a if delta > 0 else arm])
            (wins if delta > 0 else losses).append((len(contributors), len(needed)))
            if w == "combined":
                detail.append(dict(wave=r["wave"], arm=a, issue=issue, repo=r["repo"],
                                   delta=delta, registered=r["registered"], rank=r[a],
                                   successfulIds=" ".join(e["id"] for e in contributors),
                                   needsVariablesIds=" ".join(e["id"] for e in needed)))
        assert (len(wins), len(losses)) == (int(s["gain"]), int(s["loss"]))
        assert sum(changes.values()) == len(wins) - len(losses)
        summary = dict(wave=w, arm=a, hits=s["hits"], gain=len(wins), loss=len(losses),
                       pairedP=format(paired_p(len(wins), len(losses)), '.9g'),
                       repos=len(changes), positive=sum(v > 0 for v in changes.values()),
                       negative=sum(v < 0 for v in changes.values()),
                       repoFlipP=format(by_repo(list(changes.values())), '.9g'))
        for label, rows in (("gain", wins), ("loss", losses)):
            summary[label + "AnyNeed"] = sum(y > 0 for _, y in rows)
            summary[label + "AllNeed"] = sum(x == y for x, y in rows)
            summary[label + "Edits"] = sum(x for x, _ in rows)
            summary[label + "NeedEdits"] = sum(y for _, y in rows)
        summaries.append(summary)
    quality = []
    for wave in ("combined", *WAVES):
        panel = [r for r in channels if wave in ("combined", r["wave"])]
        for label in ("all", "single", "multiple", "neither", "logs", "frames", "both"):
            data = [r for r in panel if label in ("all", "single" if r["lines"] == 1 else "multiple",
                                                   r["channel"])]
            n = len(data)
            assert n and all(r["lines"] > 0 for r in data)
            found = sum(r["reached"] > 0 for r in data)
            z = 1.959963984540054
            mid = (found + z*z/2) / (n + z*z)
            err = z * sqrt(found*(1 - found/n) + z*z/4) / (n + z*z)
            quality.append(dict(wave=wave, group=label, reports=n, withPath=found,
                                wilsonLow=round(max(0, mid-err), 5), wilsonHigh=round(min(1, mid+err), 5),
                                **{k: sum(r[k] > 0 for r in data) for k in
                                   ("full_dates", "repeated_threads", "timed_ids", "repeated_ids", "logKeys",
                                    "stackKeys", "logMatches", "frameMatches", "logCalls", "frameCalls")},
                                noRoot=sum(r["channel"] == "neither" for r in data),
                                **{k: sum(r[k] for r in data) for k in
                                   ("lines", "distinct_lines", "mapped", "reached", "needsVariables",
                                    "registered", "reachable", "reachableOnly")}))
    return dict(changes=detail, paired=summaries, channels=channels, quality=quality)


if __name__ == "__main__":
    assert __debug__
    for name, rows in audit().items():
        from tempfile import TemporaryDirectory
        dest = OUT / (name + ".csv")
        save(dest, rows)
        with TemporaryDirectory() as work:
            fresh = Path(work) / dest.name
            save(fresh, rows)
            assert dest.read_bytes() == fresh.read_bytes()
