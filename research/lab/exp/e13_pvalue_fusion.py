"""E13 Calibrated evidence fusion: p-values from a per-case healthy null versus reciprocal rank fusion.

Question
    Is a calibrated combination of modalities (metrics, logs, trace latency, trace errors) better than
    reciprocal rank fusion (RRF), which only uses ranks and ignores how large a score is?

Hypothesis
    Raw channel scores are on different scales (metric z, Poisson z, trace z). Ranks throw away the
    magnitude: a service that is extreme in one channel and quiet in the others looks the same as a
    service that is mildly high in all. If we turn each channel into a p-value with a label-free null,
    then Fisher / Stouffer / Tippett combination can use the magnitude and should beat RRF.

Calibration without labels
    For every channel the null is built from the SAME case's healthy history. We compute the channel at
    K pseudo-boundaries inside the pre-injection history, and pool the null scores over all services of
    the case (one pooled null per channel and case). The p-value of a service is
        p = (1 + #{null >= observed}) / (1 + #null).
    A channel the service does not have (no spans, no log templates) gets p = 1.
    Two window families are used; the null windows always have the same lengths as the observed windows,
    because z-scores depend on window length:
      short   observed pre=(-120,0) post=(0,60); null boundaries t0 in {-540,-480,-420,-360,-300,-240}
              with pre=(t0-120,t0), post=(t0,t0+60)   (K=6). Variant names without suffix.
      default observed pre=(-300,0) post=(0,180) (the standard windows); null boundaries
              t0 in {-420,-360,-300,-240,-180} with pre=(t0-300,t0), post=(t0,t0+180)   (K=5).
              Variant names with suffix "_defwin".
    The stored range is [-720,420). All null windows end before the injection (t <= 0 in the fault view).
    The runner also scores a control window shifted by -360 s; there the first stored 360 s are missing,
    so null windows with less than 50 percent of their expected rows are skipped (K is smaller, possibly 0;
    then every p is 1 and the ranking is all ties). Read the separation AUROC of this experiment with that
    in mind; the fault-window accuracy is the main result.

Variants (short windows unless "_defwin")
    rrf                  baseline: signals.rrf over raw metric, log and trace-latency scores (as e00 rrf_all)
    rrf_4ch              rrf over metric, log, trace latency and trace error (same channels as the p-value variants)
    rrf_short_win        rrf_4ch on the short windows (matched windows for the p-value variants)
    metric_max_z         plain metric max z (default windows)
    log_template_z       plain log template z (default windows)
    fisher               sum of -2 ln p
    stouffer             sum of max(0, z) with z = norm.isf(p) (one-sided; p = 1 adds nothing)
    min_p                Tippett: score = -min p (p is discrete, so many ties; ties are scored as ties)
    max_channel_rank     max over channels of the rank-normalized raw score (calibration-free, tie-heavy)
    fisher_no_metric / fisher_no_log / fisher_no_trace   ablation: remove one channel group
    fisher_shuffled_channel   control: the p-values of the log channel are permuted among services
                              (fixed seed per case); shows the cost of one bad channel

Support / refutation
    Support: fisher (or stouffer) beats rrf_4ch / rrf_short_win with a paired delta whose cluster
    bootstrap interval excludes 0 on most datasets, and the ablations lose accuracy when a useful
    channel is removed. Refutation: no better than rrf, or only better in one system. The shuffled
    control must lose accuracy compared to fisher; if it does not, the log channel adds nothing and
    the comparison of fusion rules is not informative on that dataset.
"""
from __future__ import annotations

from functools import lru_cache
import math
import zlib

import numpy as np
from scipy.stats import norm

from research.lab import signals

META = {"id": "e13", "title": "Calibrated p-value fusion versus reciprocal rank fusion",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT", "RE2-SS", "RE3-SS"],
        "baseline": "rrf"}

FAMILIES = {
    "short": {"obs_pre": (-120.0, 0.0), "obs_post": (0.0, 60.0), "pre_len": 120.0, "post_len": 60.0,
              "t0s": (-540.0, -480.0, -420.0, -360.0, -300.0, -240.0), "suffix": ""},
    "default": {"obs_pre": None, "obs_post": None, "pre_len": 300.0, "post_len": 180.0,
                "t0s": (-420.0, -360.0, -300.0, -240.0, -180.0), "suffix": "_defwin"},
}
MIN_COVER = 0.5
_template = lru_cache(maxsize=200000)(signals.template)


# ---------------------------------------------------------------- trace channels (one pass per window)
def _prepare_spans(view):
    """Arrays of the whole stored span range; None when there are no spans."""
    spans = view.traces(-1e9, 1e9)
    if spans.empty:
        return None
    service = spans["service"].astype("category")
    return {"t": spans["t"].to_numpy(float), "code": service.cat.codes.to_numpy(),
            "names": list(service.cat.categories),
            "ld": np.log1p(spans["duration"].to_numpy(float)),
            "err": signals.is_error_status(spans["status"]).to_numpy()}


def _trace_window(prep, pre, post):
    """Same formulas as signals.trace_scores(what='latency') and what='error', in one pass."""
    if prep is None:
        return {}, {}
    t = prep["t"]
    idx = np.nonzero((t >= pre[0]) & (t < post[1]))[0]
    if idx.size == 0:
        return {}, {}
    codes = prep["code"][idx]
    order = np.argsort(codes, kind="stable")
    idx, codes = idx[order], codes[order]
    tw = t[idx]
    cuts = np.flatnonzero(np.diff(codes)) + 1
    latency, error = {}, {}
    for part in np.split(np.arange(idx.size), cuts):
        service = prep["names"][codes[part[0]]]
        in_pre, in_post = tw[part] < pre[1], tw[part] >= post[0]
        rows = idx[part]
        n_a, n_b = int(in_pre.sum()), int(in_post.sum())
        if n_a < 5 or n_b < 5:
            continue
        flag = prep["err"][rows]
        p0, p1 = flag[in_pre].mean(), flag[in_post].mean()
        pooled = (p0 * n_a + p1 * n_b) / (n_a + n_b)
        error[service] = float(abs(p1 - p0) / math.sqrt(max(pooled * (1 - pooled), 1e-4) * (1 / n_a + 1 / n_b)))
        x, y = prep["ld"][rows][in_pre], prep["ld"][rows][in_post]
        x, y = x[np.isfinite(x)], y[np.isfinite(y)]
        if len(x) < 5 or len(y) < 5:
            continue
        latency[service] = float(abs(np.median(y) - np.median(x)) / max(signals.robust_sigma(x), 0.05))
    return latency, error


# ---------------------------------------------------------------- channels and null
def _channels(view, prep, pre, post):
    out = {"metric": signals.metric_scores(view, pre=pre, post=post)}
    if view.has_logs:
        out["log"] = signals.log_scores(view, pre, post, key=_template)
    if view.has_traces:
        latency, error = _trace_window(prep, pre, post)
        out["tlat"], out["terr"] = latency, error
    keep = set(view.candidates)
    return {name: {s: v for s, v in scores.items() if s in keep and math.isfinite(v)}
            for name, scores in out.items()}


def _covered(view, pre, post):
    frame = view.metrics(pre[0], post[1])
    n_pre = int((frame.t < pre[1]).sum())
    n_post = int((frame.t >= post[0]).sum())
    return n_pre >= MIN_COVER * (pre[1] - pre[0]) and n_post >= MIN_COVER * (post[1] - post[0])


def _family(view, prep, spec):
    obs_pre = spec["obs_pre"] or view.pre
    obs_post = spec["obs_post"] or view.post
    observed = _channels(view, prep, obs_pre, obs_post)
    null = {name: [] for name in observed}
    windows = 0
    for t0 in spec["t0s"]:
        pre, post = (t0 - spec["pre_len"], t0), (t0, t0 + spec["post_len"])
        if post[1] > 0 or not _covered(view, pre, post):
            continue
        windows += 1
        for name, scores in _channels(view, prep, pre, post).items():
            null[name].extend(scores.values())
    return {"observed": observed, "null": {k: np.sort(np.array(v, dtype=float)) for k, v in null.items()},
            "windows": windows}


def _pvalues(observed: dict, null: np.ndarray, services) -> dict:
    n = len(null)
    result = {}
    for service in services:
        value = observed.get(service)
        if value is None or not math.isfinite(value):
            result[service] = 1.0
        else:
            ge = n - int(np.searchsorted(null, value, side="left"))
            result[service] = (1.0 + ge) / (1.0 + n)
    return result


_CACHE: dict = {}


def _bundle(view):
    key = (view.cid, view.shift)
    if key not in _CACHE:
        if len(_CACHE) >= 2:
            _CACHE.clear()
        prep = _prepare_spans(view) if view.has_traces else None
        families = {name: _family(view, prep, spec) for name, spec in FAMILIES.items()}
        for name, fam in families.items():
            fam["p"] = {c: _pvalues(fam["observed"][c], fam["null"][c], view.candidates) for c in fam["observed"]}
        _CACHE[key] = families
    return _CACHE[key]


# ---------------------------------------------------------------- combination rules
GROUPS = {"metric": ("metric",), "log": ("log",), "trace": ("tlat", "terr")}


def _select(p: dict, drop: str | None = None):
    skip = set(GROUPS.get(drop, ()))
    return {c: v for c, v in p.items() if c not in skip}


def _fisher(p):
    services = {s for v in p.values() for s in v}
    return {s: float(sum(-2.0 * math.log(v[s]) for v in p.values())) for s in services}


def _stouffer(p):
    services = {s for v in p.values() for s in v}
    return {s: float(sum(max(0.0, float(norm.isf(v[s]))) for v in p.values())) for s in services}


def _min_p(p):
    services = {s for v in p.values() for s in v}
    return {s: -float(min(v[s] for v in p.values())) for s in services}


def _max_rank(observed, candidates):
    ranks = [signals.rank_normalize(scores, candidates) for scores in observed.values() if scores]
    if not ranks:
        return {}
    return {s: max(r[s] for r in ranks) for s in candidates}


def _shuffle_log(p, candidates, seed):
    if "log" not in p:
        return p
    names = sorted(candidates)
    values = [p["log"][s] for s in names]
    order = np.random.default_rng(seed).permutation(len(names))
    return {**p, "log": {s: values[i] for s, i in zip(names, order)}}


def _empty(p):
    return not p or all(not v for v in p.values())


def build(ctx):
    seed = ctx.seed

    def fam_variants(name, spec):
        suffix = spec["suffix"]

        def get(view):
            return _bundle(view)[name]

        def with_p(rule, drop=None):
            def run(view):
                p = _select(get(view)["p"], drop)
                return {} if _empty(p) else rule(p)
            return run

        def shuffled(view):
            p = _shuffle_log(_select(get(view)["p"]), view.candidates, seed + zlib.crc32(view.cid.encode()))
            return {} if _empty(p) else _fisher(p)

        return {
            f"fisher{suffix}": with_p(_fisher),
            f"stouffer{suffix}": with_p(_stouffer),
            f"min_p{suffix}": with_p(_min_p),
            f"max_channel_rank{suffix}": lambda view: _max_rank(get(view)["observed"], view.candidates),
            f"fisher_no_metric{suffix}": with_p(_fisher, "metric"),
            f"fisher_no_log{suffix}": with_p(_fisher, "log"),
            f"fisher_no_trace{suffix}": with_p(_fisher, "trace"),
            f"fisher_shuffled_channel{suffix}": shuffled,
        }

    def raw(view, family, channels):
        observed = _bundle(view)[family]["observed"]
        return signals.rrf([observed[c] for c in channels if c in observed], view.candidates)

    variants = {
        "rrf": lambda v: raw(v, "default", ("metric", "log", "tlat")),
        "rrf_4ch": lambda v: raw(v, "default", ("metric", "log", "tlat", "terr")),
        "rrf_short_win": lambda v: raw(v, "short", ("metric", "log", "tlat", "terr")),
        "metric_max_z": lambda v: _bundle(v)["default"]["observed"]["metric"],
    }
    if ctx.has_logs:
        variants["log_template_z"] = lambda v: _bundle(v)["default"]["observed"].get("log", {})
    for name, spec in FAMILIES.items():
        variants.update(fam_variants(name, spec))
    return variants
