"""Audit drift76 from published tables, without access to Java sources or ticket text."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

from whole.fit_audit import ROOT, indexed, table, save
from whole.transfer_audit67 import OLD, family, hit, block_p

ARMS = ("owner", "method", "operator", "joint", "rotate")
OPS = ("stack", "tabs", "namespace", "bytes", "uri123", "uri125")
START = "distant"


def ids(row, key):
    values = list(map(int, row[key].split()))
    assert values == sorted(set(values))
    return set(values)


def collect(src, witness):
    def bundle(folder, suffix):
        return [r for w in OLD for r in table(folder / f"{w}{suffix}.csv")]

    checks = indexed(bundle(witness, ""))
    proofs = indexed(bundle(src, "-receipts"))
    cases = indexed(bundle(src, "-cases"))
    old = indexed(bundle(ROOT / "branches72", "-proofs"))
    old42 = indexed(bundle(ROOT / "constraints42", "-receipts"))
    pairs = indexed(bundle(ROOT / "constraints42", "-paired"))
    inv = indexed([r for r in table(ROOT / "pm-transfer/inventory.csv") if r["wave"] in OLD])
    assert len(cases) == 228
    assert all(v.keys() == cases.keys() for v in (checks, proofs, old, old42, pairs, inv))
    assert tuple(sum(int(r[v]) for r in inv.values()) for v in ("pool", "methods", "files")) == (
        3159772, 3159713, 302918)
    assert sorted((r["operator"], r["failed"], r["control"]) for r in table(src / "probes.csv")) == sorted(
        (kind, "1", "0") for kind in OPS)
    labels = defaultdict(dict)
    for r in bundle(src, "-edits"):
        k, i = r["issue"], int(r["id"])
        assert k in cases and i not in labels[k] and r["wave"] == cases[k]["wave"]
        assert 1 <= i <= int(cases[k]["candidates"])
        labels[k][i] = r
    lookup = {(k, i): r["distant"] for k, entries in labels.items() for i, r in entries.items()}
    for folder in ("constraints42", "branches72"):
        archived = bundle(ROOT / folder, "-edits")
        assert len(archived) == len(lookup) == 1027
        assert {(r["issue"], int(r["id"])): r["distant"] for r in archived} == lookup
    source = indexed(table(Path("results/chooser63.csv")))
    flags = {k: (source[k]["difficult"] == "1", source[k]["separate"] == "1") for k in cases}
    for k, c in cases.items():
        p, w = proofs[k], checks[k]
        assert c["wave"] == p["wave"] == w["wave"] == inv[k]["wave"]
        assert c["repo"] == old42[k]["repo"] and family(c["repo"]) == source[k]["family"]
        assert all(c[x] == source[k][x] for x in ("repo", "wave", "separate", "labels", "distant"))
        assert all(c[x] == pairs[k][x] for x in ("group", "candidates", "labels", "distant"))
        assert (c["group"] != "near") == flags[k][0]
        assert c["candidates"] == p["pool"] == inv[k]["pool"]
        assert p["graph"] == old[k]["graph"] == inv[k]["graph"]
        assert p["files"] == old42[k]["files"] == inv[k]["files"]
        assert all(p[x] == old[k][x] == old42[k][x] for x in ("order", "pool", "distant"))
        assert p["names"] == w["names"]
        assert int(w["names"]) == sum(int(w[x]) for x in
                                      ("unmatched", "ambiguous", "sameStem", "observed", "uniqueMoved"))
        assert len(labels[k]) == int(c["labels"])
        owners, ops = ids(w, "ownerIDs"), ids(w, "operatorIDs")
        assert len(owners & ops) == int(w["both"]) and len(owners | ops) == int(c["jointN"])
        assert len(owners) == int(c["ownerN"]) <= int(c["methodN"])
        assert len(ops) == int(c["operatorN"]) and c["jointN"] == c["rotateN"]
        assert int(c["jointN"]) <= int(p["scanned"]) <= int(inv[k]["methods"])
        allowed = sum(1 << i for i, op in enumerate(OPS) if op in p["rules"].split("+"))
        for i, t in labels[k].items():
            mask = int(t["mask"])
            assert 0 <= mask <= 63 and mask & ~allowed == 0
            assert bool(mask) == (i in ops) and int(t["operatorMark"]) == int(bool(mask))
            assert int(t["ownerMark"]) == int(i in owners) <= int(t["methodMark"])
            assert int(t["jointMark"]) == int(i in owners) + int(i in ops)
        for a in (START, *ARMS):
            assert min((int(t[a]) for t in labels[k].values()), default=0) == int(c[a])
            if a == START:
                continue
            assert p[a+"N"] == c[a+"N"]
            assert sum(int(t[a+"Mark"]) > 0 for t in labels[k].values()) == int(c[a+"Edits"])
            enter, drop = ids(w, a+"In"), ids(w, a+"Out")
            assert not enter & drop and all(0 < i <= int(p["pool"]) for i in enter | drop)
            assert len(enter) == int(p[a+"In"]) and len(drop) == int(p[a+"Out"])
            assert len(enter) - len(drop) == int(w[a+"After"]) - int(w["before"])
            assert int(w[a+"After"]) <= 10 and int(w["before"]) <= 10
            assert enter & labels[k].keys() == {i for i,t in labels[k].items() if hit(t[a]) > hit(t[START])}
            assert drop & labels[k].keys() == {i for i,t in labels[k].items() if hit(t[a]) < hit(t[START])}
            assert all(t[a] == t[START] for t in labels[k].values() if int(t[START]) <= 6)
            assert all(int(labels[k][i][a+"Mark"]) > 0 for i in enter & labels[k].keys())
            assert (p[a] == p[START]) == (int(w[a+"Changed"]) == 0)
            if int(c[a+"N"]) == 0:
                assert p[a] == p[START]
    return cases, labels, proofs, checks, flags


def cohorts(cases, flags):
    all_ids = set(cases)
    hard = {k for k in cases if flags[k][0]}
    separate = {k for k in hard if flags[k][1]}
    review = set(indexed(table(ROOT / "transfers67/diagnostic.csv")))
    assert review == set(indexed(table(Path("results/review75.csv"))))
    assert review <= hard and (len(hard), len(separate), len(review), len(review & separate)) == (145, 101, 41, 32)
    repos = {cases[k]["repo"] for k in review}
    families = {family(repo) for repo in repos}
    external = {k for k in cases if cases[k]["repo"] not in repos}
    outside = {k for k in cases if family(cases[k]["repo"]) not in families}
    assert outside <= external <= all_ids - review
    return dict(all=all_ids, difficult=hard, separate=separate, reviewed=review,
                reviewedSeparate=review & separate, other=hard - review, otherFamilies=hard & outside,
                otherRepos=hard & external, allOther=all_ids - review, allOtherRepos=external,
                allOtherFamilies=outside, near=all_ids - hard)


def compare(cases, keys, a, b):
    by_repo, by_family = Counter(), Counter()
    diffs = {}
    for k in sorted(keys):
        r = cases[k]
        delta = hit(r[b]) - hit(r[a])
        diffs[k] = delta
        by_repo[r["repo"]] += delta
        by_family[family(r["repo"])] += delta
    gain = [k for k in diffs if diffs[k] > 0]
    loss = [k for k in diffs if diffs[k] < 0]
    return dict(gained=len(gain), lost=len(loss), gains=" ".join(gain), losses=" ".join(loss),
                pReport=f"{block_p(diffs):.8g}", pRepo=f"{block_p(by_repo):.8g}",
                pFamily=f"{block_p(by_family):.8g}")


def main(src, witness, out):
    cases, labels, proofs, checks, flags = collect(src, witness)
    groups = cohorts(cases, flags)
    summary = {(r["group"], r["arm"]): r for r in table(src / "summary.csv")}
    assert len(summary) == 35
    totals, blocks, contrasts, signals, moves = [], [], [], [], []
    counters = {}
    for k, c in sorted(cases.items()):
        p, w = proofs[k], checks[k]
        repo = c["repo"]
        context = dict(issue=k, repo=repo, family=family(repo), difficult=int(flags[k][0]),
                       separate=int(flags[k][1]), reviewed=int(k in groups["reviewed"]))
        record = dict(**context, names=p["names"], rules=p["rules"], files=p["files"], scanned=p["scanned"],
                      invalid=p["invalid"], both=w["both"], before=c["distant"])
        for arm in ARMS:
            baseline, now = int(c["distant"]), int(c[arm])
            before, after = hit(baseline), hit(now)
            marked, edits = int(c[arm+"N"]), int(c[arm+"Edits"])
            entered, dropped = ids(w, arm+"In"), ids(w, arm+"Out")
            assert after <= bool(before or edits)
            counters[k, arm] = dict(n=1, pool=int(p["pool"]), labels=int(c["labels"]),
                before=before, after=after, active=int(marked>0), marked=marked, edits=edits,
                supported=int(edits>0), ceiling=int(bool(before or edits)),
                reorders=int(w[arm+"Changed"])>0, changed=int(w[arm+"Changed"]),
                enters=int(bool(entered)), entered=len(entered), dropped=len(dropped),
                enteredEdits=len(entered & labels[k].keys()), droppedEdits=len(dropped & labels[k].keys()),
                improved=int(0 < now < baseline), worsened=int(0 < baseline < now))
            record.update({arm:c[arm], arm+"N":marked, arm+"Edits":edits, arm+"In":len(entered),
                           arm+"Out":len(dropped), arm+"Delta":after-before})
        signals.append(record)
        for i, t in sorted(labels[k].items()):
            if any(int(t[a+"Mark"]) or hit(t[a]) != hit(t[START]) for a in ARMS):
                reason = " ".join(x for j,x in enumerate(OPS) if int(t["mask"]) & (1<<j))
                moves.append(dict(**context, id=i, operation=reason, distant=t["distant"],
                             **{a:t[a] for a in ARMS}, **{a+"Mark":t[a+"Mark"] for a in ARMS}))

    for name, keys in groups.items():
        by_repo, by_family = defaultdict(set), defaultdict(set)
        for k in keys:
            repo = cases[k]["repo"]
            by_repo[repo].add(k)
            by_family[family(repo)].add(k)
        for arm in ARMS:
            def aggregate(members):
                return {col:sum(counters[k, arm][col] for k in members)
                        for col in counters[next(iter(members)), arm]}

            counts = aggregate(keys)
            diff = compare(cases, keys, START, arm)
            assert counts["after"]-counts["before"] == diff["gained"]-diff["lost"]
            assert counts["after"] <= counts["ceiling"] <= len(keys)
            row = dict(group=name, arm=arm, repos=len(by_repo), families=len(by_family), **counts, **diff)
            if (name,arm) in summary:
                ref = summary.pop((name,arm))
                assert all(str(row[x]) == v for x,v in ref.items())
            totals.append(row)
            for unit, bins in (("repo",by_repo), ("family",by_family)):
                for key, members in sorted(bins.items()):
                    delta = compare(cases, members, START, arm)
                    blocks.append(dict(group=name, unit=unit, key=key, arm=arm, **aggregate(members),
                                       **{x:delta[x] for x in ("gained","lost","gains","losses")}))
        for left, right in (("method","owner"), ("owner","joint"), ("operator","joint"),
                            ("method","joint"), ("rotate","joint")):
            contrasts.append(dict(group=name, left=left, right=right,
                leftHits=sum(hit(cases[k][left]) for k in keys),
                rightHits=sum(hit(cases[k][right]) for k in keys),
                **compare(cases, keys, left, right)))
    assert not summary
    out.mkdir(exist_ok=True)
    for key, data in (("totals",totals), ("blocks",blocks), ("contrasts",contrasts),
                      ("evidence",signals), ("changes",moves)):
        save(out / (key+".csv"), data)
    print("Verified",len(cases),"reports, 3159772 candidates, 1027 edits,",len(blocks),"blocks")


if __name__ == "__main__":
    assert __debug__
    src = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT / "drift76"
    main(src, Path(sys.argv[2]) if len(sys.argv)>2 else src / "witness",
         Path(sys.argv[3]) if len(sys.argv)>3 else src / "audit")
