"""E34: silent root among several silent services (repair of the E25/E29 mask design).

Question
    E25 and E29 hid the telemetry of the true root only. Then the root is the single candidate
    without data, and the graph-free rule "the service without data is the suspect" would score
    1.00. Is the code-derived link (log site -> RPC target) still useful when the root is one of
    SEVERAL services without telemetry?

Scenario (built in custom(); labels choose what to hide and score the result, nothing is fitted)
    Hide logs, metrics and own spans of the root AND of a random share of the other candidates
    (30 % and 60 %; 3 seeded draws per case).

Rankers on the masked view
    silent_rule            1 for every candidate without any log line and metric column, else 0
                           (graph-free; expected Top-1 = 1 / number of silent services)
    anchor_cpg             E29: change of caller log lines that the code ties to an RPC target
    text_mention           E29: caller log lines that name the service
    caller_log_graph       E29: error-log change of static callers
    silent_x_<ranker>      the ranker restricted to silent candidates (silent first, ordered by ranker)
    silent_x_anchor_perm1..3   wrong-link controls (anchor targets permuted)

Support: silent_x_anchor_cpg is above silent_rule and above every permuted control.
Refutation: silent_x_anchor_cpg equals silent_rule or the permuted controls.

build() returns the unmasked reference rankers only, because masking needs the labels.
"""
from __future__ import annotations

import zlib

import numpy as np

from research.lab import core, signals
from research.lab.exp import e29_log_anchors as e29

META = {"id": "e34", "title": "Silent root among several silent services",
        "datasets": ["RE3-OB", "RE2-OB", "RE3-TT"], "baseline": "metric_max_z"}

SHARES = (0.3, 0.6)
DRAWS = (1, 2, 3)


class MaskedSet:
    """A view without the telemetry of a set of services."""

    def __init__(self, view, services, tag):
        self._view, self._services = view, set(services)
        for name in ("dataset", "system", "candidates", "shift", "has_logs", "has_traces", "pre", "post"):
            setattr(self, name, getattr(view, name))
        self.cid = f"{view.cid}-set-{tag}"

    def metrics(self, lo=None, hi=None):
        frame = self._view.metrics(lo, hi)
        return frame.drop(columns=[c for c in frame.columns if c.rpartition("_")[0] in self._services])

    def logs(self, lo=None, hi=None):
        frame = self._view.logs(lo, hi)
        return frame.loc[~frame.service.isin(self._services)] if len(frame) else frame

    def traces(self, lo=None, hi=None):
        frame = self._view.traces(lo, hi)
        return frame.loc[~frame.service.isin(self._services)] if len(frame) else frame

    def release(self):
        self._view.release()


def silent(view) -> set:
    """Candidates with no log line and no metric column in the window (label-free)."""
    logs = view.logs(view.pre[0], view.post[1])
    seen = set(logs.service.unique()) if len(logs) else set()
    seen |= {c.rpartition("_")[0] for c in view.metrics(view.pre[0], view.post[1]).columns}
    return {c for c in view.candidates if c not in seen}


def restricted(view, scores: dict) -> dict:
    quiet = silent(view)
    top = max(scores.values(), default=0.0) + 1.0
    return {c: (top + scores.get(c, 0.0) if c in quiet else scores.get(c, 0.0)) for c in view.candidates}


def build(ctx):
    variants, _ = e29.rankers(ctx)
    return {name: variants[name] for name in ("metric_max_z", "anchor_cpg", "text_mention")}


def custom(ctx):
    try:
        truth = core.load_truth(ctx)
        index, views = core.open_dataset(ctx)
        base, anchors = e29.rankers(ctx)
        rankers = {"silent_rule": lambda v: {c: 1.0 for c in silent(v)}}
        for name in ("anchor_cpg", "text_mention", "caller_log_graph", "anchor_perm1", "anchor_perm2", "anchor_perm3"):
            rankers[name] = base[name]
            rankers[f"silent_x_{name}"] = lambda v, f=base[name]: restricted(v, f(v))
        anchored = {t for a in anchors for t in a["targets"]}
        rows: dict = {share: {name: {"all": [], "anchored_root": []} for name in rankers} for share in SHARES}
        sizes: dict = {share: [] for share in SHARES}
        for view in views():
            root = truth[view.cid]["service"]
            others = sorted(c for c in view.candidates if c != root)
            for share in SHARES:
                for draw in DRAWS:
                    rng = np.random.default_rng(zlib.crc32(f"{view.cid}:{share}:{draw}".encode()))
                    count = max(1, int(round(share * len(others))))
                    hidden = [root, *rng.choice(others, size=count, replace=False).tolist()]
                    masked = MaskedSet(view, hidden, f"{share}-{draw}")
                    sizes[share].append(len(silent(masked)))
                    for name, function in rankers.items():
                        try:
                            scores = function(masked)
                        except Exception:
                            scores = {}
                        result = core.outcome(scores, view.candidates, root)
                        rows[share][name]["all"].append(result)
                        if root in anchored:
                            rows[share][name]["anchored_root"].append(result)
            view.release()

        def table(outcomes):
            if not outcomes:
                return None
            return {"n": len(outcomes), "top1": round(float(np.mean([o["top1"] for o in outcomes])), 4),
                    "top3": round(float(np.mean([o["top3"] for o in outcomes])), 4),
                    "mrr": round(float(np.mean([o["rr"] for o in outcomes])), 4)}
        return {"scenario": "telemetry of the root and of a random share of other services is hidden; "
                            "3 draws per case; labels build the scenario and score it",
                "candidates": len(ctx.candidates), "anchors": len(anchors),
                "roots_with_anchor": sorted(anchored & {t["service"] for t in truth.values()}),
                "mean_silent_services": {str(s): round(float(np.mean(v)), 2) for s, v in sizes.items()},
                "masked": {str(share): {name: {group: table(values) for group, values in groups.items()}
                                        for name, groups in block.items()} for share, block in rows.items()}}
    except Exception as error:  # keep the runner's result file
        return {"error": f"{type(error).__name__}: {error}"}
