"""Shared experiment core: label-free case views, tie-aware scoring, runner.

An experiment module in research/lab/exp exposes
    META = {"id": "e01", "title": ..., "datasets": [...], "baseline": "<variant>"}
    def build(ctx) -> dict[str, Callable[[CaseView], dict[str, float]]]
Each variant maps a CaseView to {service: suspicion score}; higher is more
suspicious. Missing services share the last place. A module can also expose
    def custom(ctx) -> dict
for results that are not service rankings. Variants never see labels: the
runner reads truth.json only after all rankings of a case are stored.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import importlib
import json
import math
from pathlib import Path
import pkgutil
import time
import traceback

import numpy as np
import pandas as pd

PRE = (-300.0, 0.0)
POST = (0.0, 180.0)
CONTROL_SHIFT = -360.0


class CaseView:
    """Telemetry of one window. Time 0 is the decision boundary."""

    def __init__(self, folder: Path, cid: str, dataset: str, system: str, candidates: list[str],
                 shift: float = 0.0, has_logs: bool = True, has_traces: bool = True):
        self._folder, self.cid, self.dataset, self.system = folder, cid, dataset, system
        self.candidates, self.shift = list(candidates), shift
        self.has_logs, self.has_traces = has_logs, has_traces
        self.pre, self.post = PRE, POST
        self._cache: dict[str, pd.DataFrame] = {}

    def _load(self, name: str) -> pd.DataFrame:
        if name not in self._cache:
            path = self._folder / f"{name}.parquet"
            frame = pd.read_parquet(path) if path.exists() else pd.DataFrame({"t": pd.Series(dtype="float64")})
            if self.shift:
                frame = frame.assign(t=frame.t - self.shift)
            if name == "traces" and "service" in frame:
                # RE2-OB spans say 'frontendservice' where metrics and logs say 'frontend'.
                known = set(self.candidates)
                alias = {s: s[:-len("service")] for s in frame.service.unique()
                         if s not in known and s.endswith("service") and s[:-len("service")] in known}
                if alias:
                    frame = frame.assign(service=frame.service.replace(alias))
            self._cache[name] = frame
        return self._cache[name]

    def _cut(self, name: str, lo, hi) -> pd.DataFrame:
        frame = self._load(name)
        lo = self.pre[0] if lo is None else lo
        hi = self.post[1] if hi is None else hi
        return frame.loc[(frame.t >= lo) & (frame.t < hi)]

    def logs(self, lo=None, hi=None) -> pd.DataFrame:
        """Columns: t, service, message."""
        return self._cut("logs", lo, hi)

    def metrics(self, lo=None, hi=None) -> pd.DataFrame:
        """Columns: t and one column per '<service>_<kind>' metric."""
        return self._cut("metrics", lo, hi)

    def traces(self, lo=None, hi=None) -> pd.DataFrame:
        """Columns: t, traceID, spanID, parentSpanID, service, op, method, duration (us), status."""
        return self._cut("traces", lo, hi)

    def release(self):
        self._cache.clear()


@dataclass
class Context:
    dataset: str
    system: str
    store: Path
    candidates: list[str]
    has_logs: bool
    has_traces: bool
    seed: int = 20261211
    notes: dict = field(default_factory=dict)
    artifacts: Path | None = None  # static artifacts of builder.py, when META["artifacts"] is true


def open_dataset(ctx: "Context", dataset: str | None = None):
    """Return (index, views) of a dataset in the same store root. views() yields fault-window CaseViews."""
    root = ctx.store.parent / (dataset or ctx.dataset)
    index = json.loads((root / "index.json").read_text())

    def views(shift: float = 0.0):
        for cid in index["cases"]:
            yield CaseView(root / cid, cid, index["dataset"], index["system"], index["candidates"], shift,
                           index["has_logs"], index["has_traces"])
    return index, views


def load_truth(ctx: "Context", dataset: str | None = None) -> dict:
    """Labels {cid: {service, fault, case, repetition}}. For custom() only: training folds and scoring.

    A custom experiment that reads labels must state its split (for example leave-one-system-out)
    in the result and must never fit on a case that it scores.
    """
    return json.loads((ctx.store.parent / (dataset or ctx.dataset) / "truth.json").read_text())


def outcome(scores: dict, candidates: list[str], truth: str) -> dict:
    """Tie-aware rank statistics of the true service.

    Services with equal score share positions a..b. Credit at k is the share
    of those positions that are within k; reciprocal rank is their mean 1/p.
    """
    values = {}
    for name in candidates:
        value = scores.get(name) if scores else None
        values[name] = float(value) if value is not None and math.isfinite(float(value)) else -math.inf
    own = values[truth]
    above = sum(1 for value in values.values() if value > own)
    tied = sum(1 for value in values.values() if value == own)
    first, last = above + 1, above + tied
    positions = range(first, last + 1)
    result = {"first": first, "last": last, "rr": sum(1.0 / p for p in positions) / tied}
    for k in (1, 3, 5):
        result[f"top{k}"] = max(0, min(last, k) - first + 1) / tied
    order = sorted(candidates, key=lambda name: (-values[name], name))
    result["head"] = order[:3]
    finite = sorted((v for v in values.values() if math.isfinite(v)), reverse=True)
    result["conf"] = float(finite[0] - np.median(finite)) if finite else 0.0
    return result


def auroc(positive: list[float], negative: list[float]) -> float | None:
    if not positive or not negative:
        return None
    ranks = pd.Series(positive + negative).rank(method="average").to_numpy()
    total = ranks[:len(positive)].sum()
    return float((total - len(positive) * (len(positive) + 1) / 2) / (len(positive) * len(negative)))


def cluster_bootstrap(values: np.ndarray, families: list[str], seed: int, rounds: int = 2000):
    """95% interval of the mean, resampling whole (service, fault) families."""
    names = sorted(set(families))
    groups = [values[[i for i, f in enumerate(families) if f == name]] for name in names]
    sums = np.array([g.sum() for g in groups])
    sizes = np.array([len(g) for g in groups])
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(names), size=(rounds, len(names)))
    means = sums[picks].sum(axis=1) / sizes[picks].sum(axis=1)
    return [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


def summarize(records: dict, truth: dict, baseline: str | None, seed: int) -> dict:
    """records[variant][cid] = {'fault': outcome, 'control': outcome, 'error': str?}"""
    summary = {}
    cids = sorted(truth)
    families = [f"{truth[c]['service']}|{truth[c]['fault']}" for c in cids]
    base = None
    if baseline in records:
        base = np.array([records[baseline][c]["fault"]["top1"] for c in cids])
    for variant, cases in records.items():
        fault = [cases[c]["fault"] for c in cids]
        top1 = np.array([o["top1"] for o in fault])
        entry = {"n": len(cids), "errors": sum(1 for c in cids if cases[c].get("error")),
                 "top1": float(top1.mean()), "top3": float(np.mean([o["top3"] for o in fault])),
                 "top5": float(np.mean([o["top5"] for o in fault])),
                 "mrr": float(np.mean([o["rr"] for o in fault])),
                 "top1_ci": cluster_bootstrap(top1, families, seed)}
        by_service, by_fault = {}, {}
        for c, o in zip(cids, fault):
            by_service.setdefault(truth[c]["service"], []).append(o["top1"])
            by_fault.setdefault(truth[c]["fault"], []).append(o["top1"])
        entry["macro_top1"] = float(np.mean([np.mean(v) for v in by_service.values()]))
        entry["top1_by_fault"] = {k: round(float(np.mean(v)), 4) for k, v in sorted(by_fault.items())}
        entry["top1_by_service"] = {k: round(float(np.mean(v)), 4) for k, v in sorted(by_service.items())}
        heads = [o["head"][0] for o in fault if o["head"]]
        if heads:
            common = pd.Series(heads).value_counts()
            entry["most_predicted"] = [str(common.index[0]), int(common.iloc[0])]
        controls = [cases[c]["control"] for c in cids if cases[c].get("control")]
        if controls:
            entry["separation_auroc"] = auroc([o["conf"] for o in fault], [o["conf"] for o in controls])
        if base is not None and variant != baseline:
            delta = top1 - base
            entry["vs_baseline"] = {"delta_top1": float(delta.mean()),
                                    "ci": cluster_bootstrap(delta, families, seed + 1),
                                    "better": int((delta > 1e-9).sum()), "worse": int((delta < -1e-9).sum())}
        summary[variant] = entry
    return summary


def load_experiment(prefix: str):
    import research.lab.exp as package
    for module in pkgutil.iter_modules(package.__path__):
        if module.name.split("_")[0] == prefix or module.name == prefix:
            return importlib.import_module(f"research.lab.exp.{module.name}")
    raise KeyError(f"No experiment module for {prefix}")


def list_experiments() -> list:
    import research.lab.exp as package
    names = sorted(m.name for m in pkgutil.iter_modules(package.__path__) if m.name[0] == "e")
    return [importlib.import_module(f"research.lab.exp.{name}") for name in names]


def run(prefix: str, dataset: str, store: Path, output: Path, limit: int | None = None,
        control: bool = True, artifacts: Path | None = None) -> dict:
    module = load_experiment(prefix)
    root = store / dataset
    index = json.loads((root / "index.json").read_text())
    ctx = Context(dataset=dataset, system=index["system"], store=root, candidates=index["candidates"],
                  has_logs=index["has_logs"], has_traces=index["has_traces"], artifacts=artifacts)
    started = time.time()
    result = {"experiment": module.META, "dataset": dataset, "revision": index["revision"],
              "candidates": len(index["candidates"])}
    cids = index["cases"][:limit] if limit else index["cases"]
    if hasattr(module, "build"):
        variants = module.build(ctx)
        records = {name: {} for name in variants}
        for cid in cids:
            views = {"fault": CaseView(root / cid, cid, dataset, ctx.system, ctx.candidates, 0.0,
                                       ctx.has_logs, ctx.has_traces)}
            if control:
                views["control"] = CaseView(root / cid, cid, dataset, ctx.system, ctx.candidates,
                                            CONTROL_SHIFT, ctx.has_logs, ctx.has_traces)
            stored = {name: {} for name in variants}
            for kind, view in views.items():
                for name, function in variants.items():
                    try:
                        stored[name][kind] = function(view) or {}
                    except Exception as error:  # a failed variant stays in the denominator
                        stored[name][kind] = {}
                        stored[name]["error"] = f"{type(error).__name__}: {error}"[:300]
                        stored[name]["trace"] = traceback.format_exc()[-600:]
                view.release()
            for name in variants:
                records[name][cid] = stored[name]
        truth = {cid: value for cid, value in json.loads((root / "truth.json").read_text()).items() if cid in cids}
        scored = {}
        for name, cases in records.items():
            scored[name] = {}
            for cid in cids:
                entry = {kind: outcome(cases[cid].get(kind), ctx.candidates, truth[cid]["service"])
                         for kind in ("fault", "control") if kind in cases[cid]}
                if "error" in cases[cid]:
                    entry["error"] = cases[cid]["error"]
                scored[name][cid] = entry
        result["summary"] = summarize(scored, truth, module.META.get("baseline"), ctx.seed)
        result["errors"] = sorted({f"{name}: {cases[cid]['error']}" for name, cases in records.items()
                                   for cid in cids if "error" in cases[cid]})[:20]
        first_error = next((cases[cid]["trace"] for cases in records.values() for cid in cids
                            if "trace" in cases[cid]), None)
        if first_error:
            result["first_trace"] = first_error
        result["cases"] = {cid: {"service": truth[cid]["service"], "fault": truth[cid]["fault"],
                                 "rank": {name: [scored[name][cid]["fault"]["first"], scored[name][cid]["fault"]["last"]]
                                          for name in scored},
                                 "head": {name: scored[name][cid]["fault"]["head"][:1] for name in scored}}
                           for cid in cids}
    if hasattr(module, "custom"):
        result["custom"] = module.custom(ctx)
    if ctx.notes:
        result["notes"] = ctx.notes
    result["seconds"] = round(time.time() - started, 1)
    output.mkdir(parents=True, exist_ok=True)
    (output / f"{module.META['id']}-{dataset}.json").write_text(json.dumps(result, indent=1, default=str) + "\n")
    return result


def main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exp", required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--artifacts", type=Path)
    args = parser.parse_args(argv)
    result = run(args.exp, args.dataset, args.store, args.out, args.limit, artifacts=args.artifacts)
    for name, entry in result.get("summary", {}).items():
        print(f"{name:34s} top1={entry['top1']:.3f} top3={entry['top3']:.3f} mrr={entry['mrr']:.3f} err={entry['errors']}")
    if result.get("errors"):
        print("ERRORS", *result["errors"][:5], sep="\n  ")
        print(result.get("first_trace", ""))


if __name__ == "__main__":
    main()
