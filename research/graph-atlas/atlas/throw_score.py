"""Reconcile direct throw observations and compare promotion at fixed prior ranks."""

import csv
import gzip
import hashlib
import json
import lzma
import os
import sys
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

from .throw_screen import WAVES, base, cohort, dest, read, save

modes = ("exact", "fallback", "cause_exact", "cause_fallback")


def write(name, rows):
    path = dest / (name + ".csv")
    if not path.exists():
        save(path, rows)
    assert read(path) == [{k: str(v) for k, v in r.items()} for r in rows]


def classify(declared, simple, resolved):
    if resolved:
        return "exact" if resolved == declared else "contradiction"
    name = declared.rsplit(".", 1)[-1].rsplit("$", 1)[-1]
    return "fallback" if simple == name else "unresolved_other"


def promoted(matches, production, mode):
    return {
        s["id"]
        for s in matches
        if s["role"] in ("cause", "thread", "bare")
        and s["id"] in production
        and (not mode.startswith("cause_") or s["role"] == "cause")
        and (
            s["status"] == "exact"
            or (mode.endswith("fallback") and s["status"] == "fallback")
        )
    }


def result(prior, labels, group):
    # The pairs are ordered lexicographically. No continuous score bonus is fitted.
    scores = {i: (int(i in group), v) for i, v in prior.items()}
    ranked = sorted(scores.values(), reverse=True)
    threshold = ranked[9]
    best = max(scores[i] for i in labels)
    worst = sum(s >= best for s in ranked)
    # Independent counting within promoted and residual lists.
    local = [i for i in labels if i in group] or labels
    peak = max(prior[i] for i in local)
    check = (0 if best[0] else len(group)) + sum(
        (i in group) == bool(best[0]) and v >= peak for i, v in prior.items()
    )
    assert worst == check
    return {
        "promoted": len(group),
        "edited": len(group & labels),
        "rank": worst,
        "block": threshold[0],
        "cutoff": threshold[1],
        "first": 1 + sum(s > threshold for s in ranked),
        "last": sum(s >= threshold for s in ranked),
    }


def project_sign(diffs):
    outcomes = Counter({0: 1})
    for x in diffs.values():
        if x:
            other = Counter()
            for n, count in outcomes.items():
                other[n + x] += count
                other[n - x] += count
            outcomes = other
    return sum(
        c for n, c in outcomes.items() if abs(n) >= abs(sum(diffs.values()))
    ) / sum(outcomes.values())


def export():
    root = Path(os.environ["THROW_CACHE"])
    receipts = {x["issue"]: x for x in read(base / "alternatives/graphs.csv")}
    screens = []
    matches = []
    for w in WAVES:
        folder = root / w
        headers = cohort(w)
        for screen in read(folder / "screen.csv"):
            k = screen["issue"]
            data = json.loads((folder / (k + ".json")).read_bytes())
            stats = data["stats"]
            ref = receipts.pop(k)
            assert all(
                str(stats[x]) == ref[x]
                for x in ("methods", "parsed", "sourceInvocations")
            )
            assert (
                data["parser"] == ref["parser"]
                and screen["manifest"] == ref["manifest"]
            )
            query = headers.pop(k)
            stamp = hashlib.sha256(
                json.dumps(
                    [data["classes"], data["parser"], screen, query], sort_keys=True
                ).encode()
            ).hexdigest()
            assert stamp == data["stamp"]
            screens.append(
                {
                    **screen,
                    **{x: data[x] for x in ("order", "classes", "parser", "stamp")},
                    **{
                        x: stats.get(x, 0)
                        for x in (
                            "throws",
                            "direct",
                            "literal",
                            "attributed",
                            "syntax",
                            "diagnostics",
                        )
                    },
                    "digest_sites": len(data["sites"]),
                }
            )
            for index, site in enumerate(data["sites"]):
                keys = [(t, r) for t, r, h in query if h == site["digest"]]
                assert keys and (not site["resolved"] or site["kind"] == "DECLARED")
                for t, r in keys:
                    matches.append(
                        dict(
                            issue=k,
                            site=index + 1,
                            **site,
                            header=t,
                            role=r,
                            status=classify(t, site["simple"], site["resolved"]),
                        )
                    )
        assert not headers
    assert len(screens) == 232 and not receipts
    write("screen", screens)
    write("matches", matches)


def score():
    observations = defaultdict(list)
    for s in read(dest / "matches.csv"):
        assert s["role"] in ("cause", "thread", "bare")
        assert classify(s["header"], s["simple"], s["resolved"]) == s["status"]
        observations[s["issue"]].append(s)
    screens = {r["issue"]: r for r in read(dest / "screen.csv")}
    cases = []
    controls = []
    thresholds = []
    for w in WAVES:
        headers = cohort(w)
        targets = defaultdict(set)
        with gzip.open(base / w / "targets.tsv.gz", "rt") as f:
            for t in csv.DictReader(f, delimiter="\t"):
                targets[t["issue"]].add(t["method"])
        refs = {
            r["issue"]: r
            for r in read(base / w / "all-audit.csv")
            if r["primary"] == "1"
        }
        with lzma.open(base / w / "methods.tsv.xz", "rt") as f:
            reader = csv.reader(f, delimiter="\t")
            names = next(reader)
            assert names[4] == "prior_score"
            for k, lines in groupby(reader, lambda x: x[0]):
                if k not in refs:
                    continue
                ref = refs.pop(k)
                screen = screens.pop(k)
                assert screen["wave"] == w and screen["repo"] == ref["repo"]
                assert all(screen[x] == ref[x] for x in ("syntax", "manifest"))
                seen = observations.pop(k, [])
                obs = headers.pop(k)
                assert len(obs) == int(screen["headers"]) and len(
                    {s["site"] for s in seen}
                ) == int(screen["digest_sites"])
                assert all((s["header"], s["role"], s["digest"]) in obs for s in seen)
                assert int(screen["attributed"]) == int(bool(seen))
                assert int(screen["causes"]) == sum(r == "cause" for _, r, _ in obs)
                rows = list(lines)
                order = hashlib.sha256()
                for r in rows:
                    if r[1].isdecimal():
                        order.update(("R\t" + "\t".join(r[1:4]) + "\n").encode())
                assert order.hexdigest() == screen["order"], k
                prior = {r[1]: float(r[4] or 0.0) for r in rows}
                production = {r[1] for r in rows if r[3] == "1" and r[1].isdecimal()}
                assert len(prior) == len(rows) == int(ref["pool"])
                assert {s["id"] for s in seen} <= prior.keys() | {"0"}
                groups = {m: promoted(seen, production, m) for m in modes}
                # Attach edit membership only once the promoted sets have been fixed.
                freq = Counter(r[2] for r in rows)
                gold = {r[1] for r in rows if r[2] in targets[k] and freq[r[2]] == 1}
                assert len(gold) == int(ref["mapped"]) == int(ref["gold"]) > 0
                baseline = result(prior, gold, set())
                a = baseline["rank"]
                assert a == int(ref["initialized"])
                reachable = int(ref["deep_receiver_targets"]) > 0
                row = {
                    "wave": w,
                    "issue": k,
                    "repo": ref["repo"],
                    "pool": len(rows),
                    "mapped": len(gold),
                    "prior": a,
                    "outside": int(a > 10 and not reachable),
                    "receiver": int(reachable),
                    "headers": len(obs),
                    "causes": sum(r == "cause" for _, r, h in obs),
                    "lexical": int(screen["coincident_files"]) > 0,
                    "digest_sites": screen["digest_sites"],
                    "unresolved_type": len(
                        {s["site"] for s in seen if not s["resolved"]}
                    ),
                    "unresolved_call": len(
                        {s["site"] for s in seen if s["constructor"] == "0"}
                    ),
                    "contradictions": sum(s["status"] == "contradiction" for s in seen),
                }
                row["lexical"] = int(row["lexical"])
                for m, group in groups.items():
                    x = result(prior, gold, group) if group else baseline
                    for fld in ("promoted", "edited", "rank"):
                        row[m + "_" + fld] = x[fld]
                    thresholds.append(dict(issue=k, mode=m, **x))
                for i in sorted({s["id"] for s in seen}, key=int):
                    if i == "0":
                        continue
                    r = rows[int(i) - 1]
                    assert r[1] == i
                    controls.append(
                        dict(
                            issue=k,
                            id=i,
                            method=r[2],
                            production=r[3],
                            edit=int(i in gold),
                            prior=sum(v >= prior[i] for v in prior.values()),
                            **{
                                m: sum(
                                    (int(j in g), v) >= (int(i in g), prior[i])
                                    for j, v in prior.items()
                                )
                                for m, g in groups.items()
                            },
                        )
                    )
                cases.append(row)
        assert not refs and not headers
        print("verified", w, len(cases), flush=True)
    assert len(cases) == 232 and not screens and not observations
    check_bounds(cases)
    write("cases", cases)
    write("methods", controls)
    write("cutoffs", thresholds)
    summaries = []
    for g, ws in (
        ("earlier", WAVES[:-1]),
        ("fourteenth", WAVES[-1:]),
        ("combined", WAVES),
    ):
        rows = [r for r in cases if r["wave"] in ws]
        for scope in ("all", "outside", "outside_with_header"):
            sub = [
                r
                for r in rows
                if scope == "all"
                or (r["outside"] and (scope == "outside" or r["headers"]))
            ]
            for m in modes:
                cmp = Counter()
                blocks = Counter()
                for r in sub:
                    x, y = r["prior"], r[m + "_rank"]
                    delta = int(y <= 10) - int(x <= 10)
                    blocks[r["repo"]] += delta
                    for k, v in (
                        ("prior", x <= 10),
                        ("hits", y <= 10),
                        ("gain", delta > 0),
                        ("loss", delta < 0),
                        ("up", y < x),
                        ("down", y > x),
                        ("active", r["headers"] > 0),
                        ("causes", r["causes"] > 0),
                        ("screen", r["lexical"]),
                        ("digest", int(r["digest_sites"]) > 0),
                        ("promoted", r[m + "_promoted"] > 0),
                        ("promoted_edit", r[m + "_edited"] > 0),
                    ):
                        cmp[k] += int(v)
                summaries.append(
                    dict(
                        group=g,
                        scope=scope,
                        model=m,
                        reports=len(sub),
                        **cmp,
                        p_project=project_sign(blocks),
                    )
                )
    write("groups", summaries)
    changes = [
        {
            "issue": r["issue"],
            "model": m,
            "prior": r["prior"],
            "rank": r[m + "_rank"],
            "edit": r[m + "_edited"],
            "hit_delta": int(r[m + "_rank"] <= 10) - int(r["prior"] <= 10),
        }
        for r in cases
        for m in modes
        if r["prior"] != r[m + "_rank"]
    ]
    write("changes", changes)


def check_bounds(rows):
    # Reconcile the original header study with the independently assembled records.
    ref = {r["group"]: r for r in read(Path("results/header-bounds.csv"))}
    for w in (*WAVES, "historical"):
        sub = [
            r
            for r in rows
            if (r["wave"] in WAVES[:-1] if w == "historical" else r["wave"] == w)
        ]
        expected = ref[w + ".strict"]
        for key, n in (
            ("reports", len(sub)),
            ("prior", sum(r["prior"] <= 10 for r in sub)),
            ("graph_or_prior", sum(1 - r["outside"] for r in sub)),
            ("active", sum(r["headers"] > 0 for r in sub)),
            ("cause", sum(r["causes"] > 0 for r in sub)),
            ("active_new", sum(r["outside"] for r in sub if r["headers"])),
            ("cause_new", sum(r["outside"] for r in sub if r["causes"])),
        ):
            assert int(expected[key]) == n, (w, key, n, expected[key])


if __name__ == "__main__":
    assert __debug__
    if sys.argv[1:] == ["export"]:
        export()
    score()
