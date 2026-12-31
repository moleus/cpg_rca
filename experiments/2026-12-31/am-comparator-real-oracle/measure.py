"""Run both command-line entry points and verify them against an independent census."""

from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import zipfile

from plan import SITES, CONTROLS

HERE = Path(__file__).resolve().parent
LABELS = ("old", "late", "fuzz", "current")
VERSIONS = ("478", "722")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return digest(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode())


def joern(directory):
    methods, calls, pairs, site_pairs = defaultdict(dict), defaultdict(dict), Counter(), Counter()
    for line in (directory / "edges.tsv").read_text().splitlines():
        tag, case, u, *values = line.split("\t")
        if tag == "M":
            name, path, start, end, external, full = values
            path = path.split(f"/src/{case}/")[-1]
            assert u not in methods[case]
            methods[case][u] = f"{path}#{start}#{name}" if external == "false" else None
        else:
            assert tag == "C"
            pairs[case, u, *values] += 1
    for line in (directory / "edges.tsv.sites").read_text().splitlines():
        case, u, site, line, name, target = line.split("\t")
        row = calls[case].setdefault(site, [methods[case][u], int(line), name, []])
        if target != "-":
            site_pairs[case, u, target, line] += 1
            row[3].append(methods[case][target] or "<external>")
    assert pairs == site_pairs
    out = {}
    for case, ids in methods.items():
        local = sorted(k for k in ids.values() if k)
        assert len(local) == len(set(local))
        out[case] = dict(
            methods=local, calls=sorted([u, i, n, sorted(vs)] for u, i, n, vs in calls[case].values())
        )
    return out


def expected(case):
    return {(u, v) for u, _, _, vs in case["sites"] for v in vs}


def edges(record):
    return {(u, v) for u, _, _, vs in record["calls"] for v in vs}


def direct(record, case):
    ids = set(record["methods"])
    bodies = {k for k, kind in case["methods"].items() if kind == "body"}
    sites = {(u, i, n) for u, i, n, vs in case["sites"]}
    site_truth = {(u, i, n, v) for u, i, n, vs in case["sites"] for v in vs}
    census = Counter((u, i, n) for u, i, n, vs in record["calls"])
    joined = {s for s in sites if census[s] == 1}
    found = {(u, i, n, v) for u, i, n, vs in record["calls"] for v in vs if u in bodies and v in bodies}
    site_known = {e for e in site_truth if e[:3] in joined and e[3] in ids}
    truth = expected(case)
    known = {(u, v) for u, v in truth if u in ids and v in ids}
    predictions = {(u, v) for u, i, n, v in found}
    count = Counter(
        bodies=len(bodies),
        mapped_bodies=len(ids & bodies),
        possible=len(bodies) ** 2,
        sites=len(sites),
        mapped_sites=len(joined),
        positive_sites=len({e[:3] for e in site_truth}),
        expected=len(truth),
        hits=len(truth & predictions),
        misses=len(known - predictions),
        unknown=len(truth - known),
        extra=len(predictions - truth),
        site_body_hits=len(site_known & found),
        site_body_misses=len(site_known - found),
        site_body_unknown=len(site_truth - site_known),
        site_body_extra=len({e for e in found if e[:3] in joined} - site_truth),
        unjoined_body_predictions=sum(e[:3] not in joined for e in found),
        abstract_pairs=sum(
            u in bodies and case["methods"].get(v) == "abstract" for u, v in edges(record)
        ),
        extras_empty_cases=len(predictions) if not truth else 0,
    )
    if "reach" in record:
        wide = {(u, v) for u, v in record["reach"] if u in bodies and v in bodies}
        positive_callers = {u for u, v in truth}
        count.update(
            wide_hits=len(truth & wide),
            wide_extra=len(wide - truth),
            wide_extra_positive_callers=sum(u in positive_callers for u, v in wide - truth),
        )
    assert count["hits"] + count["misses"] + count["unknown"] == len(truth)
    assert count["site_body_hits"] + count["site_body_misses"] + count["site_body_unknown"] == len(truth)
    return count


def total(rows):
    counts = Counter()
    for row in rows:
        counts.update(row)
    return dict(counts)


def ag_direct(compare, fixture, own, methods, targets):
    # The current source graph has no historical can_call. Feed native direct
    # targets to the exact AG score function as a separate experiment.
    mapping = {}
    for key in own["methods"]:
        p, line, n = key.split("#")
        mapping[key] = (p, int(line), n)
    pairs = edges(own)
    return compare.score(
        fixture,
        dict(
            own=(mapping, lambda u: {b for a, b in pairs if a == u}),
            joern=(methods, lambda u: targets.get(u, ())),
        ),
    )


def legacy(row):
    counts = Counter(observed=0, own_hits=0, joern_hits=0)
    for k in ("written in the caller", "made by a library or the language"):
        counts.update(
            observed=row.get(k, 0),
            own_hits=row.get(str((k, "this graph")), 0),
            joern_hits=row.get(str((k, "joern")), 0),
        )
    return counts


def verdict(row):
    if not row["observed"]:
        return "undefined"
    gap = row["own_hits"] - row["joern_hits"]
    return "own" if gap > 0 else "joern" if gap < 0 else "tie"


def paired(case, producer, official, stage):
    keep = expected(case) if stage == "full" else set(map(tuple, producer[stage]))
    return dict(
        observed=len(keep),
        own_hits=len(keep.intersection(map(tuple, producer["reach"]))),
        joern_hits=len(keep & edges(official)),
    )


def cli(w, folder, label, env, tsv, cohort, fixture="mre.zip"):
    target = w / label / "research/flow/joern"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "names.txt").write_text("\n".join(sorted(cohort)) + "\n")
    args = ["calls", tsv, w / fixture]

    def run(filename, *options):
        with (folder / (filename + ".log")).open("w") as log:
            sp.run(
                [sys.executable, "-B", target / filename, *args, *options],
                cwd=folder,
                stdout=log,
                check=True,
                env=env,
            )

    run("historical.py")
    old = (folder / "calls.json").read_bytes()
    run("compare.py", "--cases-file", "names.txt")
    assert old == (folder / "calls.json").read_bytes()
    new = json.loads((folder / "calls.v2.json").read_text())
    assert new["schema"] == "joern.calls.v2" and set(new["cases"]) == set(cohort)
    return {case: legacy(row) for case, row, seconds in json.loads(old)}, new


def omit_self(w, work):
    """Single intentionally false-negative label. Never change the primary input."""
    with zipfile.ZipFile(w / "mre.zip") as src, zipfile.ZipFile(work / "omission.zip", "w") as out:
        for i in src.infolist():
            data = src.read(i)
            if i.filename == "bugs/library_field.json":
                case = json.loads(data)
                assert len(case["edges"]) == 7
                case["edges"] = [[u, v] for u, v in case["edges"] if u != v]
                assert len(case["edges"]) == 6
                data = json.dumps(case, sort_keys=True).encode()
            out.writestr(i.filename, data)


def evaluate(w, repeat, versions):
    sys.path.insert(0, str(w / "old/research/flow/joern"))
    import compare

    work = w / f"measure{repeat}"
    work.mkdir(exist_ok=True)
    truth = json.loads((w / "oracle.json").read_text())
    with zipfile.ZipFile(w / "mre.zip") as archive:
        fixtures = {k: json.loads(archive.read("bugs/" + k + ".json")) for k in truth}

    def env(name):
        return dict(os.environ, BENCH_STATE=str(work / name / "cache"), PYTHONHASHSEED=str(17 * repeat))

    omit_self(w, work)
    omissions = {}
    producers, reports, controls, checks = {}, {}, {}, {}
    for label in LABELS:
        raw = sp.check_output([sys.executable, "-B", HERE / "own.py", w, label], env=env(label))
        producers[label] = json.loads(raw)
    for ver in versions:
        run = w / ver / f"run{repeat}"
        producers[ver] = joern(run)
        rows = (run / "edges.tsv").read_text().splitlines(keepends=True)
        for group, cohort in [("mre", SITES), ("controls", CONTROLS)]:
            graph = work / f"{ver}-{group}.tsv"
            graph.write_text("".join(r for r in rows if r.split("\t")[1] in cohort))
            for label in LABELS:
                if label == "current":
                    continue
                folder = work / ver / label / group
                old, new = cli(w, folder, label, env(label), graph, cohort)
                assert set(old) == set(cohort)
                stages = {}
                for stage in ("kept", "projected", "heuristic_only", "full"):
                    diag = {
                        case: paired(truth[case], producers[label][case], producers[ver][case], stage)
                        for case in cohort
                    }
                    if stage == "kept":
                        assert diag == old, (diag, old)
                    if stage == "full":
                        for case, row in diag.items():
                            assert all(new["cases"][case].get(k, 0) == v for k, v in row.items())
                    stages[stage] = total(diag.values())
                key = f"{label}_vs_{ver}"
                if group == "controls":
                    controls[key] = {
                        case: dict(historical=dict(old[case]), patched=new["cases"][case])
                        for case in cohort
                    }
                    continue
                before, after = total(old.values()), new["totals"]
                reports[key] = dict(
                    historical=before,
                    projected_only=stages["projected"],
                    heuristic_only=stages["heuristic_only"],
                    patched=after,
                    verdict=[verdict(before), verdict(after)],
                    case_transitions=dict(
                        Counter(
                            verdict(old[k]) + " to " + verdict(new["cases"][k])
                            for k in SITES
                            if expected(truth[k])
                        )
                    ),
                    delta_pp={
                        n: round(
                            100
                            * (
                                after[n + "_hits"] / after["observed"]
                                - before[n + "_hits"] / before["observed"]
                            ),
                            6,
                        )
                        for n in ("own", "joern")
                    },
                    legacy_counts_sha256=canonical(old),
                    ag_report_sha256=canonical(new),
                )
            if group == "mre":
                # Drop a full real case from the export, never from the fixed oracle.
                partial = work / f"{ver}-missing.tsv"
                partial.write_text(
                    "".join(
                        r
                        for r in graph.read_text().splitlines(keepends=True)
                        if r.split("\t")[1] != "library_field"
                    )
                )
                old, new = cli(w, work / ver / "missing", "old", env("old"), partial, cohort)
                t = new["totals"]
                assert (t["observed"], t["common"], t["joern_unknown"], len(old)) == (20, 13, 7, 15)
                checks[ver] = dict(historical=total(old.values()), patched=t)
                _, omitted = cli(
                    w, work / ver / "omitted", "late", env("late"), graph, cohort, work / "omission.zip"
                )
                base = reports["late_vs_" + ver]["patched"]
                after = omitted["totals"]
                assert after["observed"] == after["own_hits"] == base["own_hits"] - 1
                assert after["own_extra"] == base["own_extra"] + 1
                omissions[ver] = after
    direct_results = {}
    for name, p in producers.items():
        assert set(p) == set(truth)
        scores = {k: direct(p[k], truth[k]) for k in SITES}
        direct_results[name] = dict(
            all=total(scores.values()),
            without_seven=total(v for k, v in scores.items() if k != "library_field"),
            controls={k: dict(direct(p[k], truth[k])) for k in CONTROLS},
            canonical_output_sha256=canonical(p),
        )
    core = {}
    for ver in versions:
        methods, targets = compare.read_joern(w / ver / f"run{repeat}" / "edges.tsv")
        core[ver] = total(
            ag_direct(compare, fixtures[k], producers["current"][k], methods[k], targets[k])
            for k in SITES
            if expected(truth[k])
        )
    return dict(
        cli=reports,
        controls=controls,
        missing_export=checks,
        omitted_self_oracle=omissions,
        direct=direct_results,
        ag_score_current_direct=core,
    )


if __name__ == "__main__":
    w = Path(sys.argv[1]).resolve()
    versions = sys.argv[2:] or VERSIONS
    runs = []
    for repeat in (1, 2):
        result = evaluate(w, repeat, versions)
        (w / f"results{repeat}.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
        runs.append(result)
    assert runs[0] == runs[1]
    result.update(
        repeats=len(runs),
        oracle_audit=json.loads((w / "audit.json").read_text()),
        raw_export_hashes={
            v: [
                dict(
                    tsv=digest((w / v / f"run{r}" / "edges.tsv").read_bytes()),
                    sites=digest((w / v / f"run{r}" / "edges.tsv.sites").read_bytes()),
                )
                for r in (1, 2)
            ]
            for v in versions
        },
        artifacts={p: digest((w / p).read_bytes()) for p in ["oracle.json", "compiler.tsv", "mre.zip"]},
    )
    print(json.dumps(result, sort_keys=True, indent=2))
