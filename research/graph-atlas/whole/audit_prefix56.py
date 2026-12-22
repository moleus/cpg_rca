"""Audit incident-level changes in the opened prefix experiment without choosing weights."""
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from whole.audit_reach52 import by_repo, paired_p, hit
from whole.fit_audit import table, save
from whole.prefix56 import DEST, WAVES


def run():
    paired, projects, changes = [], [], []
    cases_seen, edits_seen = 0, 0
    for era, waves in (("historical", WAVES[:-1]), ("recent", ("twentieth", "twentyfirst"))):
        cases, labels = {}, defaultdict(list)
        for w in waves:
            for r in table(DEST / (w + "-reports.csv")):
                assert r["wave"] == w and r["issue"] not in cases
                cases[r["issue"]] = r
            for r in table(DEST / (w + "-edits.csv")):
                labels[r["issue"]].append(r)
        assert labels.keys() <= cases.keys()
        cases_seen += len(cases)
        edits_seen += sum(map(len, labels.values()))
        for k, r in cases.items():
            es = labels[k]
            assert len(es) == len({e["id"] for e in es}) == int(r["labels"])
            for a in list(r)[6:]:
                assert int(r[a]) == min((int(e[a]) for e in es), default=0)
            for e in es:
                for base in ("distant", "registered"):
                    for n in (5, 8):
                        if int(e[base]) <= n:
                            assert e[base] == e[f"{base}_data{n}"]
        arms = [("distant", a) for a in ("distant_data0", "distant_data5", "distant_data8",
                                          "distant_dataShift5", "distant_calls5", "distant_farData5")]
        arms += [("registered", a.replace("distant", "registered")) for _, a in arms]
        if era == "historical":
            arms += [("distant", "common"), ("distant", "common5"),
                     ("distant", "commonShift5"), ("common", "common5")]
        for base, arm in arms:
            for issue, r in cases.items():
                side = int(hit(r[arm])) - int(hit(r[base]))
                if side == 0:
                    continue
                prev = " ".join(e["id"] for e in labels[issue] if hit(e[base]))
                new = " ".join(e["id"] for e in labels[issue] if hit(e[arm]))
                changes.append(dict(panel=era, wave=r["wave"], repo=r["repo"], issue=issue,
                                    separate=r["separate"], hard=r["difficult"], base=base, arm=arm,
                                    before=r[base], after=r[arm], delta=side, priorIds=prev, newIds=new,
                                    reachedIds=" ".join(e["id"] for e in labels[issue] if int(e["data"]) > 0)))
            groups = {
                "all": list(cases.values()),
                "hard": [r for r in cases.values() if int(r["difficult"])],
                "separate": [r for r in cases.values() if int(r["separate"])],
                "separateHard": [r for r in cases.values() if int(r["separate"]) and int(r["difficult"])],
            }
            if era == "recent":
                groups["maven"] = [r for r in groups["all"] if r["repo"].startswith("maven-")]
                groups["relatedOther"] = [r for r in groups["all"] if not int(r["separate"])
                                         and not r["repo"].startswith("maven-")]
                assert [len(groups[x]) for x in ("maven", "separate", "relatedOther")] == [82, 86, 49]
                assert all(not int(r["separate"]) for r in groups["maven"])
            for group, rows in groups.items():
                subset = defaultdict(list)
                for r in rows:
                    subset[r["repo"]].append(r)
                def count(part):
                    a = {r["issue"] for r in part if hit(r[base])}
                    b = {r["issue"] for r in part if hit(r[arm])}
                    return dict(panel=era, group=group, base=base, arm=arm, reports=len(part),
                                before=len(a), hits=len(b), gains=len(b-a), losses=len(a-b),
                                net=len(b)-len(a))
                all_rows = count(rows)
                per = [dict(repo=repo, **count(subset[repo])) for repo in sorted(subset)]
                totals = [item["net"] for item in per]
                assert sum(totals) == all_rows["net"]
                projects.extend(per)
                paired.append(dict(**all_rows, projects=len(per), better=sum(x > 0 for x in totals),
                                   worse=sum(x < 0 for x in totals),
                                   pairedP=format(paired_p(all_rows["gains"], all_rows["losses"]), ".9g"),
                                   repoFlipP=format(by_repo(totals), ".9g")))
    assert cases_seen == 445 and edits_seen == 1687
    for name, rows in (("changes", changes), ("projects", projects), ("paired", paired)):
        path = DEST / (name + ".csv")
        save(path, rows)
        with TemporaryDirectory() as work:
            fresh = Path(work) / path.name
            save(fresh, rows)
            assert fresh.read_bytes() == path.read_bytes()
        print(name, len(rows))


if __name__ == "__main__":
    assert __debug__
    run()
