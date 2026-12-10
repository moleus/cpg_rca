"""E09 Cold start: code-derived log templates versus learned and regex templates.

Question
    A code-derived log catalog needs no training data. A learned parser (Drain3)
    needs healthy history. A regex mask needs nothing either, but it is only a
    heuristic. When the healthy history before the fault is short (a new
    deployment), does the code catalog win?

Hypothesis
    Rate-change scores (log_template_z) lose power when the pre window is short,
    because pre counts are small and noisy. A learned parser trained on a short
    pre window is worse than the regex mask (few examples, unstable clusters). The
    code catalog keeps the same template identities for any H. Variants that need
    no pre window at all (`novel_known`, `novel_keywords`) are immune to H.

Variants (H = length of the pre window in seconds, post = [0, 180) always)
    log_template_z          baseline: signals.log_scores(view), pre = [-300, 0)
    metric_max_z            reference: metric baseline
    regex_H{300,60,20,5}    signals.log_scores with signals.template, pre = [-H, 0)
    drain_H{300,60,20,5}    Drain3 (default config, in memory) trained ONLY on the
                            pre-window messages of the case (one miner per service),
                            then frozen: post messages go through match(); a message
                            that matches nothing keeps a regex-masked text key.
                            Training set: unique messages after removal of the leading
                            timestamp, in order of first appearance, at most 20000
                            messages per case (the cap only binds for TT).
    code_H{300,60,20,5}     key = set of code log sites found by StaticCatalog (OB
                            only; fallback "text:" + regex template when no site matches)
    novel_known             OB only. Rate (per second) of post-window messages that
                            match a code log site whose template text contains an
                            error word (signals.ERROR_WORDS). No pre window is used.
                            StaticCatalog exposes no error/guard flag, so the flag is
                            ERROR_WORDS on the code template text.
    novel_keywords          Same count with signals.template + ERROR_WORDS, no code.
    novel_known_flagshuffle NEGATIVE CONTROL for novel_known: the error flag of each
                            code site is replaced by a hash of the site id with the
                            same share of flagged sites (fixed seed). It should lose.

Where the code catalog exists
    Only OB datasets, and only when ctx.artifacts holds builder.py output. TT and SS
    (and OB without artifacts) run the source-free variants only. The reason is
    written into ctx.notes["catalog"].

Support / refutation
    Support: code_H5 and code_H20 beat regex_H5 and drain_H5 (paired delta CI above
    0), and novel_known beats novel_keywords. Refutation: code variants equal or
    below regex at every H (the catalog adds nothing over a mask), or novel_known is
    not better than its flag-shuffle control. Drain better than regex at H=300 and
    worse at H=5 would show the cold-start cost of learned parsers.
"""
from __future__ import annotations

import logging
import zlib

import numpy as np
import pandas as pd

from research.lab import signals

META = {"id": "e09", "title": "Cold start: code catalog vs learned vs regex log templates",
        "datasets": ["RE3-OB", "RE2-OB", "RE3-TT", "RE2-TT", "RE3-SS", "RE2-SS"],
        "baseline": "log_template_z", "artifacts": True}

HORIZONS = (300, 60, 20, 5)
POST_LEN = 180.0
MAX_TRAIN = 20000
FLAG_SEED = 20261211

logging.getLogger("drain3").setLevel(logging.WARNING)

_PAIRS: dict = {}


def _pairs(view, horizon: int) -> pd.DataFrame:
    """Unique (service, message) rows with c_pre over [-H,0), c_post over [0,180), first time."""
    key = (view.cid, view.shift, horizon)
    if key not in _PAIRS:
        if len(_PAIRS) > 24:
            _PAIRS.clear()
        logs = view.logs(-float(horizon), POST_LEN)
        if logs.empty:
            table = pd.DataFrame(columns=["service", "message", "c_pre", "c_post", "first"])
        else:
            keyed = logs.assign(early=logs.t < 0, late=logs.t >= 0)
            table = keyed.groupby(["service", "message"]).agg(
                c_pre=("early", "sum"), c_post=("late", "sum"), first=("t", "min")).reset_index()
        _PAIRS[key] = table
    return _PAIRS[key]


def _score(table: pd.DataFrame, keys: list, horizon: int) -> dict:
    """Max |poisson z| per service over keyed templates."""
    if table.empty:
        return {}
    frame = table.assign(key=keys).groupby(["service", "key"])[["c_pre", "c_post"]].sum().reset_index()
    z = signals.poisson_z(frame.c_pre.to_numpy(float), frame.c_post.to_numpy(float), float(horizon), POST_LEN)
    return frame.assign(z=np.abs(z)).groupby("service")["z"].max().to_dict()


def _timestampless(message: str) -> str:
    return signals._MASKS[0][0].sub("", message[:400])


_DRAIN: dict = {}


def _drain_keys(view, horizon: int) -> list:
    from drain3 import TemplateMiner
    from drain3.template_miner_config import TemplateMinerConfig
    key = (view.cid, view.shift, horizon)
    if key in _DRAIN:
        return _DRAIN[key]
    if len(_DRAIN) > 24:
        _DRAIN.clear()
    table = _pairs(view, horizon)
    trained = table.loc[table.c_pre > 0].sort_values(["first", "service", "message"]).head(MAX_TRAIN)
    miners: dict = {}
    for service, message in zip(trained.service, trained.message):
        miner = miners.get(service)
        if miner is None:
            miner = miners[service] = TemplateMiner(persistence_handler=None, config=TemplateMinerConfig())
        miner.add_log_message(_timestampless(message))
    keys = []
    for service, message in zip(table.service, table.message):
        miner = miners.get(service)
        cluster = miner.match(_timestampless(message)) if miner is not None else None
        keys.append("D:" + cluster.get_template() if cluster is not None else "M:" + signals.template(message))
    _DRAIN[key] = keys
    return keys


class _Catalog:
    """StaticCatalog plus the raw template text of each code site (for the error flag)."""

    def __init__(self, artifacts, services):
        from src.online.service_ranking import StaticCatalog
        self.catalog = StaticCatalog(artifacts, services)
        self.text = {service: {t["call_node_id"]: t["raw_template"] for t in matcher.templates}
                     for service, matcher in self.catalog.matchers.items()}
        self.flag = {service: {i: bool(signals.ERROR_WORDS.search(raw)) for i, raw in texts.items()}
                     for service, texts in self.text.items()}
        # Control flags: same share of flagged sites per service, chosen by a hash of the site id.
        self.shuffled = {}
        for service, flags in self.flag.items():
            share = sum(flags.values()) / max(len(flags), 1)
            self.shuffled[service] = {i: (zlib.crc32(f"{FLAG_SEED}:{service}:{i}".encode()) % 10000) < share * 10000
                                      for i in flags}

    def sites(self, service, message):
        return self.catalog.candidates(service, message)


def _code_keys(catalog: _Catalog, table: pd.DataFrame) -> list:
    keys = []
    for service, message in zip(table.service, table.message):
        found = catalog.sites(service, message)
        keys.append("calls:" + ",".join(found) if found else "text:" + signals.template(message))
    return keys


def _novel_known(catalog: _Catalog, view, flags: str) -> dict:
    table = _pairs(view, 5)
    table = table.loc[table.c_post > 0]
    totals: dict = {}
    for service, message, count in zip(table.service, table.message, table.c_post):
        table_flags = getattr(catalog, flags).get(service)
        if not table_flags:
            continue
        if any(table_flags.get(i, False) for i in catalog.sites(service, message)):
            totals[service] = totals.get(service, 0.0) + float(count)
    # Services with a catalog and no error-site message score 0, not "missing".
    for service in catalog.catalog.matchers:
        totals.setdefault(service, 0.0)
    return {service: value / POST_LEN for service, value in totals.items()}


def _novel_keywords(view) -> dict:
    table = _pairs(view, 5)
    table = table.loc[table.c_post > 0]
    if table.empty:
        return {}
    flagged = [bool(signals.ERROR_WORDS.search(signals.template(m))) for m in table.message]
    counts = table.assign(hit=np.where(flagged, table.c_post, 0)).groupby("service")["hit"].sum()
    return (counts / POST_LEN).to_dict()


def build(ctx):
    if not ctx.has_logs:
        return {}
    variants = {
        "log_template_z": lambda v: signals.log_scores(v),
        "metric_max_z": lambda v: signals.metric_scores(v),
    }
    for horizon in HORIZONS:
        variants[f"regex_H{horizon}"] = (
            lambda v, h=horizon: signals.log_scores(v, pre=(-float(h), 0.0), post=(0.0, POST_LEN)))
        variants[f"drain_H{horizon}"] = (
            lambda v, h=horizon: _score(_pairs(v, h), _drain_keys(v, h), h))
    variants["novel_keywords"] = _novel_keywords
    ctx.notes["drain_training"] = (f"unique messages without the leading timestamp, first-seen order, "
                                   f"at most {MAX_TRAIN} per case, one miner per service, default config")
    catalog = None
    if ctx.system != "ob":
        ctx.notes["catalog"] = f"skipped: no source-derived catalog for system {ctx.system}"
    elif ctx.artifacts is None or not ctx.artifacts.is_dir():
        ctx.notes["catalog"] = "skipped: ctx.artifacts is missing"
    else:
        catalog = _Catalog(ctx.artifacts, ctx.candidates)
        ctx.notes["catalog"] = {"services_with_trie": sorted(catalog.catalog.matchers),
                                "templates": {s: len(t) for s, t in catalog.text.items()},
                                "error_flagged": {s: sum(f.values()) for s, f in catalog.flag.items()}}
        if not catalog.catalog.matchers:
            ctx.notes["catalog"] = "skipped: no trie.json found under ctx.artifacts"
            catalog = None
    if catalog is not None:
        for horizon in HORIZONS:
            variants[f"code_H{horizon}"] = (
                lambda v, h=horizon: _score(_pairs(v, h), _code_keys(catalog, _pairs(v, h)), h))
        variants["novel_known"] = lambda v: _novel_known(catalog, v, "flag")
        variants["novel_known_flagshuffle"] = lambda v: _novel_known(catalog, v, "shuffled")
    return variants
