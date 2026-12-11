"""Fine-grained level: rank log statements (service, template key) instead of services. Label-free scorers.

A unit is (service, key). For Train Ticket the key is the logger location 'Class#line' printed by the
application; for Online Boutique it is the masked message template.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from research.lab import signals

Z_DEVIANT = 3.0


def unit_table(case) -> pd.DataFrame:
    lg = case.logs
    if lg.empty:
        return pd.DataFrame(columns=["service", "key", "c_pre", "c_post", "z", "text"])
    t = lg.assign(post=lg.t >= 0).groupby(["service", "key", "post"]).size().unstack(fill_value=0)
    for col in (False, True):
        if col not in t:
            t[col] = 0
    t = t.rename(columns={False: "c_pre", True: "c_post"}).reset_index()
    t["z"] = signals.poisson_z(t.c_pre.to_numpy(float), t.c_post.to_numpy(float), case.len_pre, case.len_post)
    text = lg.groupby(["service", "key"])["text"].first().reset_index()
    return t.merge(text, on=["service", "key"], how="left")


def _sequences(logs: pd.DataFrame):
    keep = logs.loc[logs.span != ""].sort_values("t")
    for (_, _, service), group in keep.groupby(["trace", "span", "service"], sort=False):
        yield service, group.key.tolist(), group.t.iloc[0]


def broken_successors(case) -> dict:
    """Pairs k1 -> k2 that follow each other in >= 90% of the pre/normal occurrences of k1 (k1 seen >= 5 times).
    Score of k1: post occurrences of k1 in a span where k2 is not the next event."""
    follow: dict = {}
    total: dict = {}
    base = [case.logs.loc[case.logs.t < 0], case.nlogs]
    for part in base:
        for service, seq, _ in _sequences(part):
            for i, k in enumerate(seq):
                nxt = seq[i + 1] if i + 1 < len(seq) else None
                total[(service, k)] = total.get((service, k), 0) + 1
                follow.setdefault((service, k), {})
                follow[(service, k)][nxt] = follow[(service, k)].get(nxt, 0) + 1
    stable = {}
    for unit, n in total.items():
        if n >= 5:
            nxt, c = max(follow[unit].items(), key=lambda kv: (kv[1], str(kv[0])))
            if nxt is not None and c / n >= 0.9:
                stable[unit] = nxt
    score: dict = {}
    for service, seq, _ in _sequences(case.logs.loc[case.logs.t >= 0]):
        for i, k in enumerate(seq):
            want = stable.get((service, k))
            if want is not None and (seq[i + 1] if i + 1 < len(seq) else None) != want:
                score[(service, k)] = score.get((service, k), 0.0) + 1.0
    return score


def span_depth(spans: pd.DataFrame) -> dict:
    parent = dict(zip(zip(spans.trace, spans.span), spans.parent))
    depth: dict = {}

    def get(trace, span):
        chain = []
        while (trace, span) not in depth:
            up = parent.get((trace, span))
            if up is None or up == "root" or (trace, up) not in parent:
                depth[(trace, span)] = 0
                break
            chain.append(span)
            span = up
        base = depth[(trace, span)]
        for i, s in enumerate(reversed(chain)):
            depth[(trace, s)] = base + i + 1
        return depth
    for trace, span in zip(spans.trace, spans.span):
        get(trace, span)
    return depth


def first_deviating(case, table, deepest: bool) -> dict:
    dev = set(zip(table.service[table.z.abs() >= Z_DEVIANT], table.key[table.z.abs() >= Z_DEVIANT]))
    if not dev:
        return {}
    post = case.logs.loc[(case.logs.t >= 0) & (case.logs.trace != "")]
    mask = [(s, k) in dev for s, k in zip(post.service, post.key)]
    post = post.loc[mask]
    if post.empty:
        return {}
    if deepest:
        depth = span_depth(case.spans)
        post = post.assign(d=[depth.get((tr, sp), -1) for tr, sp in zip(post.trace, post.span)])
        pick = post.sort_values(["trace", "d", "t"], ascending=[True, False, True]).groupby("trace").head(1)
    else:
        pick = post.sort_values(["trace", "t"]).groupby("trace").head(1)
    out: dict = {}
    for s, k in zip(pick.service, pick.key):
        out[(s, k)] = out.get((s, k), 0.0) + 1.0
    return out


def unit_variants(case, service_variants: dict) -> tuple[list, dict, dict]:
    """Returns (units, variant -> {unit: score}, text of each unit)."""
    table = unit_table(case)
    if table.empty:
        return [], {}, {}
    units = list(zip(table.service, table.key))
    text = dict(zip(units, table.text.fillna("")))
    freq = dict(zip(units, table.z.abs()))
    drop = dict(zip(units, (-table.z).clip(lower=0)))
    known = set(zip(case.nlogs.service, case.nlogs.key)) | set(zip(table.service[table.c_pre > 0], table.key[table.c_pre > 0]))
    new = {u: float(np.log1p(c)) for u, c, in zip(units, table.c_post) if u not in known and c > 0}
    out = {"rand": {u: 0.0 for u in units}, "u_freq": freq, "u_drop": drop, "u_new": new,
           "u_broken": broken_successors(case), "u_first": first_deviating(case, table, False),
           "u_deepest": first_deviating(case, table, True)}
    for name in ("set:all", "g:fr1:static:all", "g:fr1:trace:all", "g:ppr:static:all", "g:fr1:static-rl1:all",
                 "g:fr1:static-rl2:all", "g:fr1:static-rl3:all", "g:fr1:static-rev:all", "g:fr1:trace-rl1:all",
                 "g:fr1:trace-rl2:all", "g:fr1:trace-rl3:all", "g:ppr:static-rl1:all", "g:ppr:static-rl2:all",
                 "g:ppr:static-rl3:all"):
        if name in service_variants:
            svc = service_variants[name]
            out[f"two:{name}"] = {u: 1000.0 * svc.get(u[0], 0.0) + min(freq[u], 900.0) for u in units}
    return units, out, text


_LOC = re.compile(r"^([\w.$]+)#(\d+)$")


def matches(label: str, service: str, unit: tuple, unit_text: str) -> bool:
    """Does the logged unit belong to the labelled region 'start_end'?

    Fragments are the two parts of the label. Two locations 'Class#a' and 'Class#b' of the same class
    cover every logged location of that class with a <= line <= b. Otherwise a fragment matches when it is a
    case-insensitive substring of the unit key or of the first logged message. The unit must be in the labelled service.
    """
    if unit[0] != service:
        return False
    parts = [p.strip() for p in label.split("_")] if label.count("_") == 1 else [label.strip()]
    locs = [_LOC.match(p) for p in parts]
    if len(parts) == 2 and all(locs) and locs[0].group(1) == locs[1].group(1):
        m = _LOC.match(unit[1])
        if m and m.group(1) == locs[0].group(1):
            lo, hi = sorted((int(locs[0].group(2)), int(locs[1].group(2))))
            return lo <= int(m.group(2)) <= hi
        return False
    hay = (unit[1] + " " + unit_text).lower()
    return any(p.lower() in hay for p in parts if p)
