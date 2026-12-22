"""Audit the combined graph ledgers offline. No invocation of the compiler."""
import csv
import sys
from collections import Counter, defaultdict

from collect43 import (CUTS, GROUPS, PANELS, ROOT, check_edit, index, integer, metrics, read, verify)

DATA = ROOT / "whole/results"
P = DATA / "cuts43"
STATUS = ("siteSource", "siteOther", "siteUncertain", "unvisitedSites")


def load(wave):
    src, dest = DATA / wave, P / wave
    original = index([g for g in read(src / "graphs.csv") if g["view"] == "all"], "issue")
    graph = index(read(dest / "graphs.csv"), "issue")
    cases = index(read(dest / "cases.csv"), "issue")
    labels = index(read(src / "evaluation/edits.csv"), "issue", "id")
    assert len(original) == PANELS[wave] and original.keys() == graph.keys() == cases.keys()
    details = {}
    for part in ("edits", "unbound", "scope", "conflicts", "unbound-paths"):
        details[part] = defaultdict(list)
        for r in read(dest / (part + ".csv")):
            assert (r["issue"],) in original
            details[part][r["issue"]].append(r)
    for (k,), g in original.items():
        t, case = graph[k,], cases[k,]
        e, missing, scope, dup, paths = (d[k] for d in details.values())
        verify(g, t, missing, scope)
        assert len(paths) == len(missing)
        by_id = index(paths, "id")
        conflicts = {r["path"] for r in dup}
        assert len(conflicts) == integer(t, "cut_duplicate_files")
        groups = Counter(r["name"] for r in dup)
        assert len(groups) == integer(t, "cut_duplicate_types") and all(v > 1 for v in groups.values())
        for row in missing:
            p = by_id[row["id"],]
            assert all(row[c] == p[c] for c in row)
            assert p["group"].endswith("_conflict") == (p["path"] in conflicts)
            assert int(p["direct"]) == ((k, row["id"]) in labels)
        lost = {r["id"] for r in missing}
        for r in e:
            check_edit(r, labels.pop((k, r["id"])), lost)
        assert all(int(case[c]) == v for c, v in metrics(e).items())
        assert integer(g, "scannedSites") == sum(integer(g, f) for f in STATUS[:3])
        assert integer(g, "invocations") == integer(g, "scannedSites") + integer(g, "syntheticSites")
        for edge, op in (("load", "read"), ("store", "write")):
            assert integer(g, "edge_" + edge) == sum(
                integer(t, "cut_" + field + "_" + op + "s") for field in ("instance", "static"))
        assert integer(g, "unboundAccess") == sum(integer(g, "varUnbound_" + op) for op in ("read", "write"))
        assert integer(g, "varSyntax") == sum(integer(g, "var_" + mode + "_" + tag)
            for mode in ("field", "local", "parameter") for tag in ("mapped", "unbound", "ambiguous", "missing"))
        yield dict(wave=wave, issue=k, g=g, t=t, case=case, labels=e, failed=paths, scope=scope)
    assert not labels


def subsets(rows):
    for w in PANELS:
        yield w, [r for r in rows if r["wave"] == w]
    yield "all", rows


def ablations(rows):
    for wave, cohort in subsets(rows):
        for group in ("all", "difficult"):
            q = [r for r in cohort if group == "all" or int(r["case"]["difficult"])]
            for cut in ("full", *CUTS):
                changes = Counter()
                for r in q:
                    labels = r["labels"]
                    before = [e for e in labels if int(e["full"]) > 0]
                    after = [e for e in labels if int(e[cut]) > 0]
                    affected = len(after) < len(before)
                    necessary = bool(before) and not after
                    missed = not int(r["case"]["hit"])
                    changes.update(edits=len(labels), retained=len(after), lost=len(before) - len(after),
                                   longer=sum(int(e[cut]) > int(e["full"]) for e in after),
                                   with_path=int(bool(after)), any_lost=int(affected), last_lost=int(necessary),
                                   last_lost_miss=int(necessary and missed),
                                   within24=sum(int(e[cut]) <= 24 for e in after),
                                   reports24=int(any(int(e[cut]) <= 24 for e in after)),
                                   outside=int(any(e["role"] == "0" for e in after)),
                                   methods_reached=int(r["t"]["reached"]) - integer(r["t"], "cut_" + cut + "_lost"))
                if cut != "full":
                    assert changes["last_lost"] == sum(int(r["case"][cut + "Necessary"]) for r in q)
                yield dict(wave=wave, group=group, cut=cut, reports=len(q), **changes)


def variables(rows):
    for wave, q in subsets(rows):
        def total(key):
            return sum(integer(r["t"] if key.startswith("cut_") else r["g"], key) for r in q)

        def syntax(key):
            return sum(total("var_" + c + "_" + key) for c in ("field", "local", "parameter"))

        use = total("edge_use")
        unbound = total("cut_unbound_use")
        assert 0 <= unbound <= use
        yield dict(wave=wave, reports=len(q), parsed=total("parsed"), methods=total("methods"),
                   syntax=total("varSyntax"), mapped=syntax("mapped"), unbound=syntax("unbound"),
                   missing=syntax("missing"), ambiguous=syntax("ambiguous"),
                   changed_kind=sum(len(r["scope"]) for r in q),
                   extra=sum(total("varExtra_" + k) for k in CUTS[:4]),
                   unbound_reads=total("varUnbound_read"), unbound_writes=total("varUnbound_write"),
                   use=use, use_matched=use - unbound, use_unbound=unbound,
                   missing_local=total("cut_local_missing_use"), missing_parameter=total("cut_parameter_missing_use"),
                   joined_local=total("cut_local_joined"), joined_parameter=total("cut_parameter_joined"),
                   load=total("edge_load"), store=total("edge_store"), duplicate_types=total("cut_duplicate_types"),
                   identical=total("cut_identical_types"), different=total("cut_duplicate_types") - total("cut_identical_types"),
                   duplicate_files=total("cut_duplicate_files"), unbound_methods=sum(len(r["failed"]) for r in q),
                   unbound_direct=sum(int(e["direct"]) for r in q for e in r["failed"]),
                   unbound_roots=sum(int(e["role"]) > 0 for r in q for e in r["failed"]))


def calls(rows):
    for label, q in list(subsets(rows)) + [(k, [r for r in rows if r["issue"] == k])
                                           for k in ("SENTRY-1939", "MPLUGIN-452")]:
        assert q
        for group in GROUPS:
            def total(prefix):
                return sum(integer(r["t"], "cut_" + prefix + "_" + group) for r in q)
            bound, missing = (sum(integer(r["t"], "cut_bind_" + group + "_" + k) for r in q)
                              for k in ("bound", "missing"))
            counts = {key: total(key) for key in STATUS}
            yield dict(panel=label, group=group, methods=bound + missing, bound=bound, missing=missing,
                       explicit=sum(counts.values()), **counts)


def joint(rows):
    """Two separate interventions on the same baseline. Never infer their joint counterfactual."""
    original = {(r["wave"], r["issue"]): r for r in rows if r["wave"] != "nineteenth"}
    assert len(original) == 217
    for view in ("log", "stack_only", "error", "error_stack", "first_line_stack", "last_line_stack"):
        for cut in CUTS:
            counts = Counter()
            for (w, k), row in original.items():
                c = CONTEXT[w][k,]
                before = any(0 < int(e["full"]) <= 24 for e in row["labels"])
                assert before == int(c["both_path"])
                if before:
                    lost_input = not int(c[view + "_path"])
                    lost_link = not any(0 < int(e[cut]) <= 24 for e in row["labels"])
                    counts[lost_input, lost_link] += 1
            yield dict(view=view, cut=cut, reports=len(original), start=sum(counts.values()),
                       neither=counts[False, False], input_only=counts[True, False],
                       link_only=counts[False, True], each=counts[True, True])


if __name__ == "__main__":
    assert __debug__ and len(sys.argv) == 2
    CONTEXT = {w: index(read(DATA / w / "context/cases.csv"), "issue") for w in ("twentieth", "twentyfirst")}
    data = [r for wave in PANELS for r in load(wave)]
    report = {"variables": variables, "calls": calls, "ablations": ablations, "joint": joint}[sys.argv[1]]
    out = list(report(data))
    writer = csv.DictWriter(sys.stdout, fieldnames=out[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(out)
