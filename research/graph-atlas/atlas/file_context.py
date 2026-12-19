"""Transfer pre-fix evidence between candidate methods in omitted Java files."""

import gzip
import json
from collections import defaultdict

import numpy as np
from threadpoolctl import threadpool_limits

from .data import root
from .file_budget import budgets, file, manifests, order
from .receiver_features import channels
from .receiver_rank import get, history, scores, waves
from .report import by_key, hit, save
from .rerank import assemble, train
from .scenario_rank import evaluate
from .transfer import rank
from .variable_inputs import artifact

caps = (*budgets, 80, 160, 320)
weight = 0.035
base_name = "initialized"
modes = ("self", "peer", "file")
signals = ("data", "test", "both")
methods = [base_name] + [f"{m}_{s}" for m in modes for s in signals]


def strengths(names, handoff, carriers, scenarios):
    """Project only the fixed columns onto the full candidate IDs."""
    out = np.zeros((len(names), 2))
    for i, key in enumerate(names):
        h = handoff.get(key)
        if h is not None:
            assert len(h) == 27
            if h[0]:
                out[i, 0] = min(1.0, max(h[14:18]))
        if key in carriers:
            out[i, 0] = max(out[i, 0], carriers[key][4])
        if key in scenarios:
            out[i, 1] = scenarios[key][0]
    assert np.all((0 <= out) & (out <= 1))
    return out


def transfer(names, selected, evidence):
    """Compute each channel's leave-one-method-out maximum, keeping tied donors."""
    assert len(set(names)) == len(names) and evidence.shape == (len(names), 2)
    groups = defaultdict(list)
    own = np.zeros_like(evidence)
    peer = np.zeros_like(evidence)
    for i, name in enumerate(names):
        path = file(name)
        if path not in selected:
            groups[path].append(i)
            own[i] = evidence[i]
    for ids in groups.values():
        if len(ids) < 2:
            continue
        values = own[ids]
        second, first = np.sort(values, axis=0)[-2:]
        peer[ids] = np.where(values == first, second, first)
    return {"self": own, "peer": peer, "file": np.maximum(own, peer)}


def variants(initialized, context):
    out = {base_name: initialized}
    for mode, matrix in context.items():
        data, test = matrix.T
        for signal, value in zip(signals, (data, test, data + test), strict=True):
            out[mode + "_" + signal] = initialized + weight * value
    return out


def coverage(names, labels, selected, extra):
    """Count eligible methods in the files available by each cap."""
    position = {path: i for i, path in enumerate(extra, 1)}
    assert len(position) == len(extra) and not selected.intersection(position)
    assert position.keys() == {file(k) for k in names} - selected
    needed = [
        0 if file(k) in selected else position[file(k)]
        for k, ok in zip(names, labels, strict=True)
        if ok
    ]
    first = min(needed, default=None)
    stage = (
        "no_candidate"
        if first is None
        else ("in_files" if first == 0 else "missing_file")
    )
    result = {
        "stage": stage,
        "min_extra": first,
        "available_extra": len(extra),
        "eligible": len(needed),
        "eligible_in_files": needed.count(0),
    }
    for n in caps:
        result[f"extra_{n}"] = min(len(extra), n)
        result[f"with_{n}"] = sum(p <= n for p in needed)
    return result


def sources(cohort, known):
    """Use the exact past predictions and the same numerical eighth replay as file_budget."""
    if cohort == "past":
        for key in known:
            prev = json.loads(
                gzip.decompress((root / "previous" / (key + ".gz")).read_bytes())
            )
            yield (
                key,
                prev["names"],
                np.array(prev["labels"], bool),
                np.array(prev["scores"]),
            )
        return
    assert cohort == "new"
    training = history()
    assert len(training) == 387
    assert not {r[0]["repo"] for r in training} & {r["repo"] for r in known.values()}
    fitted = train(training)
    for wave in waves:
        for record in assemble(wave):
            key = record[0]["issue"]
            if key in known:
                _, names, labels, opts = evaluate(fitted, record, {}, True)
                yield key, names, labels, opts["upstream"]


def inspect(r, names, labels, upstream, selected, ref, previous):
    key = r["issue"]
    _, _, receiver = get(r)
    assert receiver["values"].keys() <= set(names)
    x = np.array(
        [receiver["values"].get(k, [0] * len(channels)) for k in names], dtype=float
    ).reshape(-1, len(channels))
    initialized = scores(upstream, x)[base_name]
    _, extra = order(names, initialized, selected)

    def inputs(kind):
        item = artifact(r, kind)
        assert item["issue"] == key
        return item["values"]

    evidence = strengths(
        names, inputs("handoff"), inputs("carriers"), inputs("scenarios")
    )
    context = transfer(names, selected, evidence)
    predictions = variants(initialized, context)

    # Evaluate only after scoring. Reconcile all available targets and reference ranks.
    truth = set(artifact(r, "remote")["gold"])
    assert truth.intersection(names) == {
        k for k, ok in zip(names, labels, strict=True) if ok
    }
    assert int(previous["gold"]) == len(truth)
    for col, values in (("upstream", upstream), (base_name, initialized)):
        assert rank(values, labels) == int(ref[col]), (key, col)
        if col + "_top" in ref:
            assert [
                names[i] for i in np.argsort(-values, kind="stable")[:10]
            ] == json.loads(ref[col + "_top"]), (key, col)
    stats = coverage(names, labels, selected, extra)
    row = dict(
        issue=key,
        repo=r["repo"],
        hypothesis=r["hypothesis"],
        selected=len(selected),
        pool=len(names),
        omitted=sum(file(k) not in selected for k in names),
        **stats,
    )
    for method, values in predictions.items():
        row[method] = rank(values, labels)
        if method != base_name:
            supported = values > initialized
            row[method + "_supported"] = int(supported.sum())
            row[method + "_targets"] = int((supported & labels).sum())
    check = ["selected", "eligible", "eligible_in_files", base_name]
    for n in budgets:
        check.extend((f"extra_{n}", f"with_{n}"))
    for col in check:
        assert row[col] == int(previous[col]), (key, col)
    return row


def threshold(rows):
    needed = sorted(r["min_extra"] for r in rows if r["min_extra"] is not None)
    goal = (4 * len(rows) + 4) // 5
    return goal, needed[goal - 1] if len(needed) >= goal else None


def availability(rows):
    goal, cap = threshold(rows)
    out = {
        "goal": goal,
        "min_cap": cap,
        "no_candidate": sum(r["min_extra"] is None for r in rows),
        "covered_0": sum(r["min_extra"] == 0 for r in rows),
    }
    for n in caps:
        out[f"covered_{n}"] = sum(r[f"with_{n}"] > 0 for r in rows)
    for name, n in (
        ("before_cap", None if cap is None or cap == 0 else cap - 1),
        ("at_cap", cap),
    ):
        out[name] = (
            None
            if n is None
            else sum(r["min_extra"] is not None and r["min_extra"] <= n for r in rows)
        )
    return out


def contrasts(rows):
    winners = {k: {r["issue"] for r in rows if hit(r, k)} for k in methods}
    for model in methods:
        controls = [base_name]
        if model.startswith(("peer_", "file_")):
            controls.append("self_" + model.split("_")[1])
        for control in controls:
            positive = winners[model]
            prior = winners[control]
            yield {
                "model": model,
                "control": control,
                "baseline": len(prior),
                "top10": len(positive),
                "gained": len(positive - prior),
                "lost": len(prior - positive),
                "changed": sum(r[model] != r[control] for r in rows),
                "supported_cases": sum(
                    r.get(model + "_supported", 0) > 0 for r in rows
                ),
                "target_cases": sum(r.get(model + "_targets", 0) > 0 for r in rows),
            }


def groups(rows):
    yield "all", "all", rows
    for field in ("hypothesis", "stage"):
        for tag in sorted({r[field] for r in rows}):
            yield field, tag, [r for r in rows if r[field] == tag]


def run(cohort):
    past = cohort == "past"
    ref = by_key("receivers-development" if past else "receivers-test")
    selected = manifests("receiver-files.tsv" if past else "eighth-files.tsv")
    known = (
        by_key("through-seven")
        if past
        else {k: r for k, r in by_key("receivers-audit").items() if int(r["clean"])}
    )
    previous = by_key("file-budget-" + cohort)
    assert (
        known.keys()
        == previous.keys()
        == {
            k
            for k, r in by_key("through-eight").items()
            if (r["dataset"] == "eighth") != past
        }
    )
    assert len(known) == (313 if past else 28)
    rows = [
        inspect(known[k], names, labels, upstream, selected[k], ref[k], previous[k])
        for k, names, labels, upstream in sources(cohort, known)
    ]
    assert len(rows) == len(known) and {r["issue"] for r in rows} == known.keys()
    return rows


def main():
    summaries, coverage_rows, thresholds = [], [], []
    for cohort in ("past", "new"):
        rows = run(cohort)
        save("file-context-" + cohort, rows)
        thresholds.append(threshold(rows)[1])
        for split, group, subset in groups(rows):
            meta = {"cohort": cohort, "split": split, "group": group, "n": len(subset)}
            coverage_rows.append(dict(**meta, **availability(subset)))
            summaries.extend(dict(**meta, **v) for v in contrasts(subset))
    save("file-context-summary", summaries)
    save("file-context-coverage", coverage_rows)
    print(
        "Smallest cap satisfying both cohorts:",
        None if None in thresholds else max(thresholds),
    )


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
