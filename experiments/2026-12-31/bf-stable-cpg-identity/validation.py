"""Oracles available only for scoring. Never pass lineage or tags to match()."""
from collections import Counter, defaultdict
import re
from identity import edge_overlap, induced, unique_join
from inputs import FIX, SAMPLE, OTHER


def weak(g):
    return {i: (f, g.labels[i], g.p[i].get("NAME"), g.p[i].get("CODE"))
            for i, f in g.file.items()}


def origin_keys(g, lines):
    # Source coordinate with known edit lineage, separate from signature and
    # structural position. Discard new lines and reject collisions on either side.
    keys = {}
    for i, f in g.file.items():
        p = g.p[i]
        old = lines[f].get(p.get("LINE_NUMBER"))
        if old is not None:
            keys[i] = f, old, p.get("COLUMN_NUMBER"), g.labels[i], p.get("CODE")
    return keys


def exact_keys(g, unchanged):
    # Byte-unchanged file audit, including nodes with no line information.
    # Label, all properties and ancestry, deliberately excluding ORDER.
    desc = {i: (g.labels[i], tuple(sorted((k, v) for k, v in g.p[i].items()
                                         if k != "ORDER")))
            for i, f in g.file.items() if f in unchanged}
    return {i: tuple(desc[x] for x in g.chain[i]) for i in desc}


def tags(g, lines):
    labels = {}
    for f, template in [(FIX, SAMPLE), ("demo/Keeper.java", OTHER)]:
        for idx, row in enumerate(template.splitlines(), 1):
            if found := re.search(r"// @(\w+)", row):
                labels[f, idx] = found[1]
    result = {}
    for i in g.calls:
        if g.p[i].get("NAME") != "hit" or i not in g.file:
            continue
        file = g.file[i]
        old = lines[file].get(g.p[i]["LINE_NUMBER"])
        if old is None:
            continue
        tag = labels[file, old]
        assert tag not in result, "More than one tagged call on line"
        result[tag] = i
    assert len(result) == len(labels) == 10
    return result


def score(mapping, truth):
    correct = sum(mapping.get(i) == j for i, j in truth.items())
    linked = sum(i in mapping for i in truth)
    return dict(correct=correct, false=linked-correct, abstain=len(truth)-linked)


def id_diagnostics(a, b):
    # Snapshot equality at an ID is a diagnostic only, never a match criterion.
    def attrs(g, i):
        if g.labels[i] == "META_DATA":
            return {k: v for k, v in g.p[i].items() if k != "ROOT"}
        return g.p[i]
    unequal = Counter(a.labels[i] for i in a.p if i not in b.p or
                      a.labels[i] != b.labels[i] or attrs(a, i) != attrs(b, i))
    return dict(changed_or_missing=dict(sorted(unequal.items())),
                exact_old_payloads=len(a.p)-unequal.total(),
                common_raw_endpoint_edges=(a.edges & b.edges).total(),
                common_raw_edges_including_export_id=(a.serialized & b.serialized).total())


def audit(a, b, lines_a, lines_b, strict, positional):
    raw = {i: i for i in a.p if i in b.p}
    unchanged = {f for f, buf in a.data.items() if b.data.get(f) == buf}
    left = exact_keys(a, unchanged)
    right = exact_keys(b, unchanged)
    truth, ambiguous = unique_join(left, right)
    # A true edge needs both endpoints correctly matched and matching
    # direction, label, property values and multiplicity.
    result = {"files": len(unchanged), "source_nodes": len(left),
              "source_edges": induced(a, left), "new_source_nodes": len(right),
              "new_source_edges": induced(b, right), "reference_nodes": len(truth),
              "reference_edges": edge_overlap(a, b, truth),
              "reference_collisions": ambiguous, "reference_calls": len(a.calls & truth.keys())}
    result["reference_equal_including_order"] = sum(a.p[i] == b.p[j] for i, j in truth.items())
    for mode, mapping in [("strict", strict), ("raw", raw)]:
        good = {i: j for i, j in truth.items() if mapping.get(i) == j}
        result[mode] = {**score(mapping, truth), "correct_edges": edge_overlap(a, b, good),
                        "correct_calls": len(a.calls & good.keys())}
    # All files, including edited files, for positions still resolvable by lineage.
    oracle, origin_amb = unique_join(origin_keys(a, lines_a), origin_keys(b, lines_b))
    calls = {i: j for i, j in oracle.items() if i in a.calls}
    methods = {"raw": raw, "position": positional, "strict": strict}
    provenance = {"reference_nodes": len(oracle), "reference_calls": len(calls),
                  "ambiguous": origin_amb}
    for mode, mapping in methods.items():
        provenance[mode] = {"nodes": score(mapping, oracle), "calls": score(mapping, calls)}
    report = {"untouched": result, "lineage": provenance, "numeric": id_diagnostics(a, b),
              "weak": unique_join(weak(a), weak(b))[1]}
    if FIX in a.data:
        x, y = tags(a, lines_a), tags(b, lines_b)
        by_kind = defaultdict(dict)
        for tag, i in x.items():
            by_kind[tag[:-1]][i] = y[tag]
        report["tagged"] = {kind: {m: score(mapping, subset) for m, mapping in methods.items()}
                            for kind, subset in by_kind.items()}
    return report
