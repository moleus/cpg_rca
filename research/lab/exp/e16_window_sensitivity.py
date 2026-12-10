"""E16 Window sensitivity: how much do results depend on the boundary and the window lengths?

Question
    Every other experiment assumes that the decision boundary is known and that the windows are
    pre=(-300,0), post=(0,180). How much does the baseline ranking change when the window lengths
    change, when the boundary is wrong, and can a method find the boundary without being told?

Hypothesis
    Top-1 is stable for post lengths of 60 s or more and for pre lengths of 120 s or more, and it
    falls fast when the boundary is wrong by more than about 60 s (the post window then contains
    pre-fault data, or the pre window contains fault data). A label-free boundary estimate from the
    count of metrics that leave their normal range is accurate enough (median error below 30 s)
    that ranking with the estimate stays close to ranking with the true boundary.

Variants (base method: signals.metric_scores, the "metric_max_z" ranking)
    metric_max_z            baseline, pre=(-300,0), post=(0,180)
    metric_post_<L>         post length L = 30, 60, 120, 180, 300, 420 s, pre fixed at 300 s
    metric_pre_<L>          pre length L = 60, 120, 300, 600 s, post fixed at 180 s
    metric_shift_<d>        boundary b = d s (d = -120, -60, -30, +30, +60, +120):
                            pre=(b-300,b), post=(b,b+180); "m" in the name means minus, "p" plus
    metric_self_boundary    boundary estimated without labels (see below), then the same windows
    metric_no_boundary      no boundary at all: the last 180 s of the stored range against the
                            first 300 s of the stored range ([-720,-420) vs [240,420) for the fault
                            window). The control window shows the same stored interval, so this
                            variant has no real fault-vs-control contrast (separation AUROC ~ 0.5).
    log_post_<L>            (datasets with logs) signals.log_scores with post length L, same sweep
    log_post_180 is the log baseline of the sweep (equal to the default log_template_z).

Self-boundary estimate (label-free, parameters fixed in advance)
    Reference interval: the first 300 s of the stored range (view time [-720,-420) for the fault
    window). Search range: [-300,+300), clipped so that it never starts before the reference ends
    (matters for the control window only). For every metric of a candidate service, per second:
    robust z = |x - median_ref| / floor, where floor = max(robust sigma_ref, 0.1*|median_ref|,
    1% of the median level of the same metric kind + 1e-9) (the same floor idea as
    signals.metric_table). Per second count the metrics with z > 4, smooth with a trailing 10 s
    rolling mean, take the first second at which the smoothed count stays above
    (median + 5 * max(robust sigma, 0.2)) of its own first third of the search range for 10
    consecutive seconds. If there is no such time, the time of the maximum of the smoothed count
    is used (fallback). Then rank with pre=(b-300,b), post=(b,b+180).
    The lower bound 0.2 on the sigma is an assumption: counts are small integers and the robust
    sigma of an all-zero reference is 0, which would turn every noise spike into a detection.

Estimated-boundary error statistics
    In ctx.notes["self_boundary"], accumulated only over fault-window calls (view.shift == 0).
    The true boundary of a fault window is 0 by construction, so the error of the estimate is the
    estimate itself. No label is read. Reported: median absolute error, share within 10 s and
    30 s, share of fallback estimates, median signed error.

Controls
    metric_no_boundary and metric_self_boundary are the "no knowledge" ends of the scale. The
    runner's control window (shifted by -360 s) must give low separation AUROC for all variants.
    There is no label-based control here; the shifted boundaries are the sensitivity probe.

Support / refutation
    Support for robustness: Top-1 of the post_60+ and pre_120+ variants stays within the
    bootstrap interval of the baseline, shifts of +-30 s change little, and self_boundary is near
    the baseline. Refutation: Top-1 drops by more than the interval for small shifts, or
    self_boundary is far from the baseline or its median error is above 30 s. Then reported
    gains of any method depend on the known boundary and cannot be used as an end-to-end claim.
"""
from __future__ import annotations

import functools
import warnings

import numpy as np
import pandas as pd

from research.lab import signals

META = {"id": "e16", "title": "Window and boundary sensitivity",
        "datasets": ["RE1-OB", "RE1-SS", "RE1-TT", "RE2-OB", "RE2-SS", "RE2-TT", "RE3-OB", "RE3-SS", "RE3-TT"],
        "baseline": "metric_max_z"}

POST_LENGTHS = (30, 60, 120, 180, 300, 420)
PRE_LENGTHS = (60, 120, 300, 600)
SHIFTS = (-120, -60, -30, 30, 60, 120)
STORED_LO, STORED_HI = -720.0, 420.0
REF_LEN = 300.0
SEARCH = (-300.0, 300.0)
Z_LEVEL, SMOOTH, SIGMAS, SIGMA_FLOOR, RUN = 4.0, 10, 5.0, 0.2, 10
PRE_LEN, POST_LEN = 300.0, 180.0

_BOUNDARY: dict = {}


@functools.lru_cache(maxsize=600_000)
def _template(message: str) -> str:
    """Same result as signals.template; memoized because windows of one case overlap."""
    return signals.template(message)


def _shift_name(d: int) -> str:
    return f"metric_shift_{'m' if d < 0 else 'p'}{abs(d)}"


def estimate_boundary(view):
    """(boundary in view time, fallback_used) or None. Label-free; cached per (case, window)."""
    key = (view.cid, view.shift)
    if key in _BOUNDARY:
        return _BOUNDARY[key]
    if len(_BOUNDARY) > 8:
        _BOUNDARY.clear()
    lo = STORED_LO - view.shift
    base = view.metrics(lo, lo + REF_LEN)
    est_lo = max(SEARCH[0], lo + REF_LEN)
    est = view.metrics(est_lo, SEARCH[1])
    candidates = set(view.candidates)
    cols = [c for c in est.columns if c != "t" and c in base.columns and signals.split_metric(c)[0] in candidates]
    result = None
    if cols and len(base) >= 60 and len(est) >= 60:
        reference = base[cols].to_numpy(float)
        current = est[cols].to_numpy(float)
        keep = np.isfinite(reference).sum(axis=0) >= 30
        reference, current = reference[:, keep], current[:, keep]
        names = [c for c, k in zip(cols, keep) if k]
        if reference.shape[1]:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                median = np.nanmedian(reference, axis=0)
                mad = 1.4826 * np.nanmedian(np.abs(reference - median), axis=0)
                q75, q25 = np.nanpercentile(reference, [75, 25], axis=0)
            sigma = np.maximum(mad, (q75 - q25) / 1.349)
            kinds = np.array([signals.split_metric(c)[1] for c in names])
            family = pd.Series(np.abs(median)).groupby(kinds).transform("median").to_numpy()
            floor = np.maximum.reduce([np.nan_to_num(sigma), 0.1 * np.abs(median), 0.01 * family + 1e-9])
            z = np.nan_to_num(np.abs(current - median) / floor, nan=0.0)
            count = (z > Z_LEVEL).sum(axis=1).astype(float)
            smooth = pd.Series(count).rolling(SMOOTH, min_periods=1).mean().to_numpy()
            t = est.t.to_numpy(float)
            ref_n = max(len(smooth) // 3, 1)
            ref = smooth[:ref_n]
            threshold = float(np.median(ref)) + SIGMAS * max(signals.robust_sigma(ref), SIGMA_FLOOR)
            above = smooth > threshold
            above[:ref_n] = False
            full = np.convolve(above.astype(int), np.ones(RUN, dtype=int), mode="valid") == RUN
            if full.any():
                result = (float(t[int(np.argmax(full))]), False)
            else:
                tail = smooth.copy()
                tail[:ref_n] = -np.inf
                result = (float(t[int(np.argmax(tail))]), True)
    _BOUNDARY[key] = result
    return result


def _windowed(view, boundary: float, pre_len: float = PRE_LEN, post_len: float = POST_LEN):
    return {"pre": (boundary - pre_len, boundary), "post": (boundary, boundary + post_len)}


def build(ctx):
    estimates: dict = {}

    def record(cid, value):
        estimates[cid] = value
        errors = np.array([v[0] for v in estimates.values()], dtype=float)
        absolute = np.abs(errors)
        ctx.notes["self_boundary"] = {
            "n_fault_cases": int(len(errors)),
            "median_abs_error_s": float(np.median(absolute)),
            "share_within_10s": float(np.mean(absolute <= 10)),
            "share_within_30s": float(np.mean(absolute <= 30)),
            "share_fallback": float(np.mean([v[1] for v in estimates.values()])),
            "median_signed_error_s": float(np.median(errors)),
            "note": "fault-window calls only; the true boundary is 0 by construction, so error = estimate; no label used",
        }

    def self_boundary(view):
        found = estimate_boundary(view)
        if found is None:
            return {}
        if view.shift == 0:
            record(view.cid, found)
        return signals.metric_scores(view, **_windowed(view, found[0]))

    def no_boundary(view):
        lo, hi = STORED_LO - view.shift, STORED_HI - view.shift
        return signals.metric_scores(view, pre=(lo, lo + REF_LEN), post=(hi - POST_LEN, hi))

    variants = {"metric_max_z": lambda v: signals.metric_scores(v)}
    for length in POST_LENGTHS:
        variants[f"metric_post_{length}"] = lambda v, n=length: signals.metric_scores(v, pre=(-PRE_LEN, 0.0), post=(0.0, float(n)))
    for length in PRE_LENGTHS:
        variants[f"metric_pre_{length}"] = lambda v, n=length: signals.metric_scores(v, pre=(-float(n), 0.0), post=(0.0, POST_LEN))
    for shift in SHIFTS:
        variants[_shift_name(shift)] = lambda v, b=float(shift): signals.metric_scores(v, **_windowed(v, b))
    variants["metric_self_boundary"] = self_boundary
    variants["metric_no_boundary"] = no_boundary
    if ctx.has_logs:
        for length in POST_LENGTHS:
            variants[f"log_post_{length}"] = lambda v, n=length: signals.log_scores(v, post=(0.0, float(n)), key=_template)
    return variants
