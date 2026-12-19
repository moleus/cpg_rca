from collections import Counter, defaultdict
from pathlib import Path
import gzip
import json

import numpy as np
from threadpoolctl import threadpool_limits

from .data import root
from .receiver_features import channels
from .receiver_rank import get, history, scores, waves
from .report import by_key, hit, save
from .rerank import assemble, train
from .scenario_rank import evaluate
from .transfer import rank
from .variable_inputs import artifact

budgets = (5, 10, 20, 40)
variants = ("initialized", "spread", "one_per_file", "support")


def file(key):
    path, span = key.rsplit(":", 1)
    assert path.endswith(".java") and span
    return path


def order(names, base, selected):
    groups = defaultdict(list)
    for i, name in enumerate(names):
        groups[file(name)].append(i)
    peak = {}
    stronger = np.zeros(len(names), dtype=int)
    support = np.zeros(len(names))
    for path, indices in groups.items():
        local = base[indices]
        best = local.max()
        peak[path] = best
        values = np.sort(local)
        stronger[indices] = len(indices) - np.searchsorted(values, local, side="right")
        if len(indices) > 1:
            support[indices] = np.where(local == best, values[-2], best)
    extra = sorted(groups.keys() - selected, key=lambda p: (-peak[p], p))
    assert np.all(base >= 0)
    return dict(
        initialized=base,
        spread=base / (1 + 0.25 * stronger),
        one_per_file=base - (stronger > 0) * (1 + base.max(initial=0)),
        support=base + 0.2 * support,
    ), extra


def inspect(r, names, base, labels, selected, audit, reference):
    key = r["issue"]
    _, _, data = get(r)
    x = np.array(
        [data["values"].get(k, [0] * len(channels)) for k in names], dtype=float
    ).reshape(-1, len(channels))
    initialized = scores(np.asarray(base), x)["initialized"]
    ordered, extra = order(names, initialized, selected)
    gold = set(artifact(r, "remote")["gold"])
    found = {k for k, ok in zip(names, labels, strict=True) if ok}
    assert found == gold.intersection(names)
    assert len(set(names)) == len(names)
    assert len(found) == int(audit["eligible"]) and len(gold) == int(audit["gold"])
    covered = {k for k in found if file(k) in selected}
    assert int(audit["all_calls_eligible"]) <= len(covered)
    positions = {m: rank(v, labels) for m, v in ordered.items()}
    assert positions["initialized"] == int(reference["initialized"])
    row = dict(
        issue=key, repo=r["repo"], hypothesis=r["hypothesis"], outside=r["outside"],
        gold=len(gold), eligible=len(found), selected=len(selected),
        gold_in_files=sum(file(k) in selected for k in gold),
        eligible_in_files=len(covered), mapped=int(audit["mapped"]),
        narrow=int(audit["receiver_eligible"]), wide=int(audit["all_calls_eligible"]),
        tied=int(bool(found) and np.sum(initialized == initialized[labels].max()) > 1),
        **positions,
    )
    for n in budgets:
        files = selected.union(extra[:n])
        row[f"extra_{n}"] = len(extra[:n])
        row[f"with_{n}"] = sum(file(k) in files for k in found)
    return row


def past():
    known = by_key("through-seven")
    ref = by_key("receivers-development")
    virtual = by_key("virtual-past")
    selected = manifests("receiver-files.tsv")
    assert known.keys() == ref.keys() == virtual.keys() == selected.keys()
    for k, r in known.items():
        prev = json.loads(gzip.decompress((root / "previous" / (k + ".gz")).read_bytes()))
        yield inspect(r, prev["names"], prev["scores"], np.array(prev["labels"], bool),
                      selected[k], virtual[k], ref[k])


def new():
    ref = by_key("receivers-test")
    virtual = by_key("virtual-new")
    selected = manifests("eighth-files.tsv")
    known = {k: r for k, r in by_key("receivers-audit").items() if int(r["clean"])}
    training = history()
    assert not {r[0]["repo"] for r in training} & {r["repo"] for r in known.values()}
    fitted = train(training)
    for w in waves:
        for record in assemble(w):
            k = record[0]["issue"]
            if k in known:
                _, names, labels, opts = evaluate(fitted, record, {}, True)
                yield inspect(known[k], names, opts["upstream"], labels,
                              selected[k], virtual[k], ref[k])


def manifests(path):
    selected = defaultdict(set)
    for line in Path(path).read_text().splitlines():
        key, name, *_ = line.split("\t")
        assert name not in selected[key] and name.endswith(".java")
        selected[key].add(name)
    return selected


def summarize(rows, cohort, group):
    total = Counter()
    for r in rows:
        stage = next((name for name in ("eligible", "eligible_in_files", "wide", "narrow")
                      if not r[name]), "reached")
        total[stage] += 1
        assert r["narrow"] <= r["wide"] <= r["eligible_in_files"] <= r["eligible"]
        assert r["mapped"] <= r["gold_in_files"]
    baseline = {r["issue"] for r in rows if hit(r, "initialized")}
    out = dict(cohort=cohort, group=group, n=len(rows),
               missing_pool=total["eligible"], missing_file=total["eligible_in_files"],
               no_wide_path=total["wide"], wide_only=total["narrow"], reached=total["reached"])
    for column in ["gold_in_files", "mapped", "eligible_in_files", *(f"with_{n}" for n in budgets)]:
        keys = {r["issue"] for r in rows if r[column]}
        out[column] = len(keys)
        out[column + "_union"] = len(keys | baseline)
    for m in variants:
        winners = {r["issue"] for r in rows if hit(r, m)}
        out[m] = len(winners)
        out[m + "_gained"] = len(winners - baseline)
        out[m + "_lost"] = len(baseline - winners)
    return out


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        output = []
        for cohort, source in (("past", past), ("new", new)):
            rows = list(source())
            expected = {k for k, r in by_key("through-eight").items()
                        if (r["dataset"] == "eighth") == (cohort == "new")}
            assert len(rows) == len(expected) and {r["issue"] for r in rows} == expected
            save("file-budget-" + cohort, rows)
            output.append(summarize(rows, cohort, "all"))
            for group in sorted({r["hypothesis"] for r in rows}):
                output.append(summarize([r for r in rows if r["hypothesis"] == group],
                                        cohort, group))
        save("file-budget-summary", output)
