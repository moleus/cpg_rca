"""E04 Onset-time ordering: the root changes first.

Question: does the time at which a service starts to change help to find the
root cause, alone or together with the dependency graph?

Hypothesis: a fault starts in the root service. Its dependents change later,
after the effect travels through calls. So the service with the earliest change
onset is the root, and an onset that is consistent with the call graph (no
callee changed earlier, no caller changed earlier) is stronger evidence.

Onset estimate. For each metric of each candidate service (all kinds):
  baseline = pre window [-300, -60): median level and robust sigma, with the
  same floors as `signals.metric_table` (10% of the level, 1% of the median
  level of the metric kind over services);
  standardized series on the scan window [-60, +180), one sample = one second;
  two one-sided CUSUMs (up and down), S_t = max(0, S_{t-1} + z_t - k) with the
  fixed slack k = 0.5, alarm when S_t > h with the fixed threshold h = 8
  sigma-seconds. Closed form: S = W - min(0, running min of W), W = cumsum(z - k),
  fully vectorized over metrics. Onset = the first sample after the last time
  that S was zero before the alarm. The direction that alarms first is used.
Service onset = the earliest onset among its alarming metrics. Services without
an alarming metric have no onset and get no score. Metrics with fewer than 30
finite baseline samples are ignored. Magnitude m is `signals.metric_scores`
(max robust z) or `signals.log_scores`; log onsets are not estimated.
Bins are 5 s wide: bin = floor((onset + 60) / 5).

Variants:
  metric_max_z, log_max_z          plain scores (baseline is metric_max_z)
  onset_first                      (1) score = -onset
  onset_bin5_metric / _log         (2) earlier 5 s bin first, then magnitude (metric z / log z)
  onset_near15_metric / _log       (3) services with onset <= earliest + 15 s, ranked by magnitude;
                                       other services get no score
  onset_graph_S_{metric,log}       (4) graph consistency. Violations v = alarming callers with an
                                       earlier bin + alarming callees with an earlier bin. Rank by
                                       fewer violations, then earlier bin, then magnitude.
        S = trace, static (only when graphdata has it), trace_rev, static_rev (reversed graph,
        CONTROL), rl1, rl2, rl3 (NEGATIVE CONTROL: trace graph with permuted identities)
  onset_latest_first               (5) CONTROL: reversed time, score = +onset
  onset_latest_bin5_metric         (5) CONTROL: later 5 s bin first, then magnitude
  onset_shuffled_s1, _s2           NEGATIVE CONTROL: onsets permuted among alarming services

Rankings among services inside a violation count / bin use average ranks of the
magnitude, so ties are deterministic. Time is assumed to be a 1 Hz grid.

Support: onset_first and the bin / graph variants beat the baseline, while the
latest-first, shuffled and relabel controls do not. Refutation: the controls do
as well as the real order, or onset variants lose to the baseline (alarms come
from metrics that drift, and latencies of callers move at the same time as the
root).
"""
import warnings

import numpy as np

from research.lab import graphs, signals

META = {"id": "e04", "title": "Onset-time ordering of anomalies",
        "datasets": ["RE2-OB", "RE3-OB", "RE2-TT", "RE3-TT"], "baseline": "metric_max_z"}

SEEDS = (1, 2, 3)
BASE_WINDOW = (-300.0, -60.0)
SCAN_WINDOW = (-60.0, 180.0)
SLACK = 0.5
ALARM = 8.0
MIN_BASE = 30
BIN = 5.0
NEAR = 15.0
_CACHE: dict = {}


def _memo(key, make, limit=64):
    if key not in _CACHE:
        if len(_CACHE) >= limit:
            _CACHE.pop(next(iter(_CACHE)))
        _CACHE[key] = make()
    return _CACHE[key]


def _clean(graph, candidates):
    names = set(candidates)
    result: dict = {}
    for caller, callees in graph.items():
        if caller not in names:
            continue
        for callee, weight in callees.items():
            if callee in names and callee != caller:
                result.setdefault(caller, {})[callee] = weight
    return result


def _observed(view):
    return _memo((view.dataset, view.cid, view.shift, "trace"), lambda: graphs.trace_graph(view))


def _base(view, family):
    def make():
        return signals.metric_scores(view) if family == "metric" else signals.log_scores(view)
    return _memo((view.dataset, view.cid, view.shift, "base", family), make)


def _cusum_onset(z, k, h):
    """z: (T, M). Returns (alarm index, onset index) per column; alarm = T when there is none."""
    steps, _ = z.shape
    w = np.cumsum(z - k, axis=0)
    s = w - np.minimum(np.minimum.accumulate(w, axis=0), 0.0)
    over = s > h
    alarm = np.where(over.any(axis=0), np.argmax(over, axis=0), steps)
    index = np.arange(steps)[:, None]
    last_zero = np.where((s <= 0) & (index <= alarm[None, :]), index, -1).max(axis=0)
    return alarm, np.minimum(last_zero + 1, alarm)


def _service_onsets(view) -> dict:
    """{service: earliest onset time over alarming metrics}; cached per case window."""
    def make():
        frame = view.metrics(BASE_WINDOW[0], SCAN_WINDOW[1])
        names = set(view.candidates)
        cols = [c for c in frame.columns if c != "t" and signals.split_metric(c)[0] in names]
        if not cols:
            return {}
        t = frame.t.to_numpy(float)
        x = frame[cols].to_numpy(dtype=float, na_value=np.nan)
        pre = x[(t >= BASE_WINDOW[0]) & (t < BASE_WINDOW[1])]
        scan_mask = (t >= SCAN_WINDOW[0]) & (t < SCAN_WINDOW[1])
        scan, scan_t = x[scan_mask], t[scan_mask]
        if len(pre) == 0 or len(scan) == 0:
            return {}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            level = np.nanmedian(pre, axis=0)
            mad = 1.4826 * np.nanmedian(np.abs(pre - level[None, :]), axis=0)
            q75, q25 = np.nanpercentile(pre, [75, 25], axis=0)
        sigma = np.maximum(mad, (q75 - q25) / 1.349)
        valid = np.isfinite(pre).sum(axis=0) >= MIN_BASE
        kinds = np.array([signals.split_metric(c)[1] for c in cols])
        family = np.zeros(len(cols))
        abs_level = np.abs(np.where(valid, level, np.nan))
        for kind in set(kinds):
            members = (kinds == kind) & valid
            if members.any():
                family[kinds == kind] = np.median(abs_level[members])
        floor = np.maximum.reduce([np.nan_to_num(sigma), 0.1 * np.nan_to_num(np.abs(level)), 0.01 * family + 1e-9])
        z = np.where(np.isfinite(scan), (scan - np.nan_to_num(level)[None, :]) / floor[None, :], 0.0)
        z[:, ~valid] = 0.0
        up_alarm, up_onset = _cusum_onset(z, SLACK, ALARM)
        down_alarm, down_onset = _cusum_onset(-z, SLACK, ALARM)
        use_up = up_alarm <= down_alarm
        alarm = np.where(use_up, up_alarm, down_alarm)
        onset = np.where(use_up, up_onset, down_onset)
        result: dict = {}
        steps = len(scan_t)
        for i, col in enumerate(cols):
            if valid[i] and alarm[i] < steps:
                service = signals.split_metric(col)[0]
                value = float(scan_t[onset[i]])
                if service not in result or value < result[service]:
                    result[service] = value
        return result
    return _memo((view.dataset, view.cid, view.shift, "onset"), make)


def _bins(onsets):
    return {s: float(np.floor((o - SCAN_WINDOW[0]) / BIN)) for s, o in onsets.items()}


def _magnitude(view, family, services):
    """Rank-normalized magnitude of the family among the given services, in [0, 1]."""
    base = _base(view, family)
    return signals.rank_normalize({s: base[s] for s in services if s in base}, list(services))


def _sources(ctx):
    static = graphs.static_graph(ctx.system)
    sources = {}
    if ctx.has_traces:
        sources["trace"] = lambda v: _clean(_observed(v), v.candidates) if v.has_traces else None
        sources["trace_rev"] = lambda v: _clean(graphs.reverse(_observed(v)), v.candidates) if v.has_traces else None
        for seed in SEEDS:
            sources[f"rl{seed}"] = (lambda s: lambda v: _clean(
                graphs.relabel(_observed(v), v.candidates, s), v.candidates) if v.has_traces else None)(seed)
    if static is not None:
        sources["static"] = lambda v: _clean(static, v.candidates)
        sources["static_rev"] = lambda v: _clean(graphs.reverse(static), v.candidates)
    return sources


def _first(view):
    onsets = _service_onsets(view)
    return {s: -o for s, o in onsets.items()}


def _latest(view):
    return dict(_service_onsets(view))


def _bin_magnitude(family, latest=False):
    def run(view):
        onsets = _service_onsets(view)
        if not onsets:
            return {}
        bins = _bins(onsets)
        names = sorted(onsets)
        magnitude = _magnitude(view, family, names)
        sign = 1.0 if latest else -1.0
        return {s: sign * bins[s] + 0.5 * magnitude[s] for s in names}
    return run


def _near(family):
    def run(view):
        onsets = _service_onsets(view)
        if not onsets:
            return {}
        first = min(onsets.values())
        base = _base(view, family)
        return {s: float(base.get(s, 0.0)) for s, o in onsets.items() if o <= first + NEAR}
    return run


def _shuffled(seed):
    def run(view):
        onsets = _service_onsets(view)
        if len(onsets) < 2:
            return {}
        names = sorted(onsets)
        values = np.array([onsets[n] for n in names])
        permuted = np.random.default_rng(1000 + seed).permutation(values)
        return {n: -float(v) for n, v in zip(names, permuted)}
    return run


def _graph_consistent(family, source, sources):
    def run(view):
        onsets = _service_onsets(view)
        if not onsets:
            return {}
        graph = sources[source](view)
        if graph is None:
            return {}
        names = list(view.candidates)
        index = {n: i for i, n in enumerate(names)}
        a = np.zeros((len(names), len(names)))
        for caller, callees in graph.items():
            for callee in callees:
                a[index[caller], index[callee]] = 1.0
        bins = _bins(onsets)
        alarmed = np.array([n in onsets for n in names])
        b = np.array([bins.get(n, np.inf) for n in names])
        earlier = alarmed[None, :] & (b[None, :] < b[:, None])  # earlier[i, j]: j alarmed in a bin before i
        violations = ((a * earlier).sum(axis=1) + (a.T * earlier).sum(axis=1))
        service_names = sorted(onsets)
        magnitude = _magnitude(view, family, service_names)
        return {n: -1000.0 * violations[index[n]] - bins[n] + 0.5 * magnitude[n] for n in service_names}
    return run


def build(ctx):
    sources = _sources(ctx)
    variants = {"metric_max_z": lambda v: signals.metric_scores(v), "onset_first": _first}
    families = ["metric"] + (["log"] if ctx.has_logs else [])
    if ctx.has_logs:
        variants["log_max_z"] = lambda v: signals.log_scores(v)
    for family in families:
        variants[f"onset_bin5_{family}"] = _bin_magnitude(family)
        variants[f"onset_near15_{family}"] = _near(family)
        for source in sources:
            variants[f"onset_graph_{source}_{family}"] = _graph_consistent(family, source, sources)
    variants["onset_latest_first"] = _latest
    variants["onset_latest_bin5_metric"] = _bin_magnitude("metric", latest=True)
    variants["onset_shuffled_s1"] = _shuffled(1)
    variants["onset_shuffled_s2"] = _shuffled(2)
    return variants
