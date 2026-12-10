"""E12 Stack traces and novel templates: tuning-free signals for code-level faults.

Question
    A code-level fault (RE3: f1..f5) often makes a service print something it never
    printed before: a new message, an exception class, a stack trace. Do (a) templates
    that never appeared in the whole available history, and (b) stack-trace lines and
    exception names identify the faulty service without any threshold tuning?

Hypothesis
    The faulty service has the most novel templates and the most new exception types,
    more than the plain rate-change baseline. Stack frames can name a different service
    than the one that prints them (a caller logs the callee's stack), so attributing
    frames to the owner package may help in TT.

Definitions (post = [0, 180); history = [-720, 0), the full stored pre-history)
    template      signals.template(message), per service
    novel         template with count 0 in history and count > 0 in post
    stack frame   regex matches per message, any of: Java `at x.y.Z(File.java:NN)`; Python
                  `File "...", line N`; Go `goroutine N` or `file.go:NN`; Node
                  `at ... (file.js:N:N)`; C# `at X.Y() in`. A message with several frames
                  counts every frame.

Variants
    log_template_z          baseline: signals.log_scores(view)
    metric_max_z            reference
    novel_templates         number of distinct novel templates of the service
    novel_weighted          sum over novel templates of log(1 + post count)
    novel_error             number of novel templates that match signals.ERROR_WORDS
    novel_templates_hist300, novel_weighted_hist300
                            the same with history [-300, 0) (sweep of the history length)
    stack_lines             |Poisson z| of the stack-frame rate, pre [-300, 0) vs post,
                            frames attributed to the service that emitted the line
    stack_lines_up          the same, increase only (negative change counts 0)
    stack_owner             Java frames attributed to the OWNER service: the candidate whose
                            name stem (suffix service / -service, prefix ts-, stem length >= 4)
                            or whole name, written without dashes, equals a run of 1 to 3
                            consecutive words of the frame's package and class (camel case and
                            dots split into words); the longest match wins; framework packages
                            (java, javax, org, com, sun, jdk, io, net, kotlin, scala) are
                            skipped. Score: |Poisson z| of the owner's frame rate. It can blame
                            a service other than the emitter.
    exception_types_new     number of distinct exception class names (`\\w+(Exception|Error)\\b`,
                            case sensitive) in post messages of the service that never appear
                            in the history of that service
    vanished_templates      CONTROL: novel_templates with history and post swapped: templates
                            seen in history, absent from post (an "absent log" signal; it is
                            expected to be poor because rare templates vanish by chance)
    vanished_frequent       templates with at least 20 history lines (so >= 5 expected in
                            post) and 0 in post
    rrf_novel_template      rrf(novel_weighted (positive only), log_template_z)

Services with no evidence score 0 (ties) in the count variants. Datasets without stack
traces simply give all-zero stack variants.

Support / refutation
    Support: novel_weighted or novel_error beat log_template_z on RE3 with a paired CI above
    0, and exception_types_new / stack_owner are above chance on TT. Refutation: novel
    variants no better than vanished_templates (the control), or the stack variants are all
    zero in the data (no stack traces are logged).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from research.lab import signals

META = {"id": "e12", "title": "Novel templates, stack frames and exception names",
        "datasets": ["RE3-OB", "RE3-TT", "RE3-SS", "RE2-OB", "RE2-TT", "RE2-SS"],
        "baseline": "log_template_z"}

HISTORY = 720.0
POST_LEN = 180.0
SHORT = 300.0

_JAVA = re.compile(r"\bat\s+((?:[A-Za-z_$][\w$]*\.)+[A-Za-z_$][\w$<>]*)\(([\w$]+)\.java:\d+\)")
_PYTHON = re.compile(r'File "[^"]+", line \d+')
_GO = re.compile(r"\bgoroutine \d+|[\w/.\-]+\.go:\d+")
_NODE = re.compile(r"\bat\s+(?:[^\s()]+\s+)?\(?[^\s()]+\.js:\d+:\d+\)?")
_CSHARP = re.compile(r"\bat\s+[\w.<>`+]+\([^)]*\)\s+in\s+")
_EXCEPTION = re.compile(r"\b\w+(?:Exception|Error)\b")
_WORDS = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+")
_FRAMEWORK = {"java", "javax", "org", "com", "sun", "jdk", "io", "net", "kotlin", "scala"}

_MEMO: dict = {}


def _message_facts(message: str) -> tuple:
    """(frame count, tuple of Java qualified class names, tuple of exception names)."""
    if message not in _MEMO:
        if len(_MEMO) > 300000:
            _MEMO.clear()
        text = message[:2000]
        java = _JAVA.findall(text)
        frames = (len(java) + len(_PYTHON.findall(text)) + len(_GO.findall(text))
                  + len(_NODE.findall(text)) + len(_CSHARP.findall(text)))
        classes = tuple(name.rsplit(".", 1)[0] for name, _ in java)
        _MEMO[message] = (frames, classes, tuple(sorted(set(_EXCEPTION.findall(text)))))
    return _MEMO[message]


def _stem(name: str) -> str | None:
    stem = name[3:] if name.startswith("ts-") else name
    for suffix in ("-service", "service"):
        if stem.endswith(suffix) and len(stem) > len(suffix):
            stem = stem[:-len(suffix)]
            break
    return stem if len(stem) >= 4 else None


class _Owners:
    def __init__(self, candidates):
        self.keys = {}
        for name in candidates:
            low = name.lower()
            keys = {low.replace("-", "")}
            if low.startswith("ts-"):
                keys.add(low[3:].replace("-", ""))
            stem = _stem(low)
            if stem:
                keys.add(stem.replace("-", ""))
            self.keys[name] = keys
        self.memo: dict = {}

    def owner(self, qualified: str):
        if qualified not in self.memo:
            parts = qualified.split(".")
            result = None
            if parts and parts[0].lower() not in _FRAMEWORK:
                words = [w.lower() for part in parts for w in _WORDS.findall(part)]
                runs = {"".join(words[i:i + n]) for n in (1, 2, 3) for i in range(len(words))}
                best = [(max(len(k) for k in keys & runs), name) for name, keys in self.keys.items() if keys & runs]
                if best:
                    result = sorted(best, key=lambda x: (-x[0], x[1]))[0][1]
            self.memo[qualified] = result
        return self.memo[qualified]


def _pairs(view) -> pd.DataFrame:
    """Unique (service, message): counts in history [-720,0), short [-300,0), post [0,180)."""
    logs = view.logs(-HISTORY, POST_LEN)
    if logs.empty:
        return pd.DataFrame(columns=["service", "message", "c_hist", "c_short", "c_post"])
    keyed = logs.assign(hist=logs.t < 0, short=(logs.t >= -SHORT) & (logs.t < 0), post=logs.t >= 0)
    return keyed.groupby(["service", "message"]).agg(
        c_hist=("hist", "sum"), c_short=("short", "sum"), c_post=("post", "sum")).reset_index()


def _templates(pairs: pd.DataFrame) -> pd.DataFrame:
    if pairs.empty:
        return pd.DataFrame(columns=["service", "key", "c_hist", "c_short", "c_post", "error"])
    unique = pd.Series(pairs.message.unique())
    mapping = dict(zip(unique, unique.map(signals.template)))
    table = pairs.assign(key=pairs.message.map(mapping)).groupby(["service", "key"])[
        ["c_hist", "c_short", "c_post"]].sum().reset_index()
    table["error"] = table["key"].map(lambda k: bool(signals.ERROR_WORDS.search(k)))
    return table


def _per_service(table: pd.DataFrame, mask: pd.Series, weight=None) -> dict:
    rows = table.loc[mask]
    if rows.empty:
        return {}
    value = np.ones(len(rows)) if weight is None else weight(rows)
    return rows.assign(v=value).groupby("service")["v"].sum().to_dict()


def build(ctx):
    if not ctx.has_logs:
        return {}
    owners = _Owners(ctx.candidates)
    cache: dict = {}
    base_cache: dict = {}

    def case(view) -> dict:
        key = (view.cid, view.shift)
        if key not in cache:
            if len(cache) > 4:
                cache.clear()
            pairs = _pairs(view)
            data = {"pairs": pairs, "templates": _templates(pairs)}
            facts = [_message_facts(m) for m in pairs.message] if not pairs.empty else []
            data["frames"] = np.array([f[0] for f in facts], dtype=float)
            data["classes"] = [f[1] for f in facts]
            data["exceptions"] = [f[2] for f in facts]
            cache[key] = data
        return cache[key]

    def base(view):
        key = (view.cid, view.shift)
        if key not in base_cache:
            if len(base_cache) > 4:
                base_cache.clear()
            base_cache[key] = signals.log_scores(view)
        return base_cache[key]

    def full(scores, view):
        return {name: float(scores.get(name, 0.0)) for name in view.candidates}

    def novel(view, kind: str, history: str = "c_hist", errors_only: bool = False):
        table = case(view)["templates"]
        if table.empty:
            return {}
        mask = (table[history] == 0) & (table.c_post > 0)
        if errors_only:
            mask &= table.error
        weight = (lambda rows: np.log1p(rows.c_post.to_numpy(float))) if kind == "weighted" else None
        return full(_per_service(table, mask, weight), view)

    def vanished(view, minimum: int):
        table = case(view)["templates"]
        if table.empty:
            return {}
        return full(_per_service(table, (table.c_hist >= minimum) & (table.c_post == 0)), view)

    def rate_z(pre, post) -> dict:
        z = signals.poisson_z(np.asarray(pre, float), np.asarray(post, float), SHORT, POST_LEN)
        return z

    def stack_lines(view, up_only: bool = False):
        data = case(view)
        pairs = data["pairs"]
        if pairs.empty:
            return {}
        frames = data["frames"]
        frame = pd.DataFrame({"service": pairs.service, "pre": pairs.c_short.to_numpy(float) * frames,
                              "post": pairs.c_post.to_numpy(float) * frames}).groupby("service").sum()
        z = rate_z(frame.pre, frame.post)
        z = np.maximum(z, 0.0) if up_only else np.abs(z)
        return full(dict(zip(frame.index, z)), view)

    def stack_owner(view):
        data = case(view)
        pairs = data["pairs"]
        if pairs.empty:
            return {}
        pre, post = {}, {}
        for classes, c_short, c_post in zip(data["classes"], pairs.c_short, pairs.c_post):
            for qualified in classes:
                target = owners.owner(qualified)
                if target is not None:
                    pre[target] = pre.get(target, 0.0) + float(c_short)
                    post[target] = post.get(target, 0.0) + float(c_post)
        if not pre:
            return full({}, view)
        names = sorted(pre)
        z = np.abs(rate_z([pre[n] for n in names], [post[n] for n in names]))
        return full(dict(zip(names, z)), view)

    def new_exceptions(view):
        data = case(view)
        pairs = data["pairs"]
        if pairs.empty:
            return {}
        history: dict = {}
        post: dict = {}
        for service, names, c_hist, c_post in zip(pairs.service, data["exceptions"], pairs.c_hist, pairs.c_post):
            if c_hist > 0:
                history.setdefault(service, set()).update(names)
            if c_post > 0:
                post.setdefault(service, set()).update(names)
        return full({s: float(len(names - history.get(s, set()))) for s, names in post.items()}, view)

    def fused(view):
        channel = {k: v for k, v in novel(view, "weighted").items() if v > 0}
        return signals.rrf([channel, base(view)], view.candidates)

    return {
        "log_template_z": base,
        "metric_max_z": lambda v: signals.metric_scores(v),
        "novel_templates": lambda v: novel(v, "count"),
        "novel_weighted": lambda v: novel(v, "weighted"),
        "novel_error": lambda v: novel(v, "count", errors_only=True),
        "novel_templates_hist300": lambda v: novel(v, "count", "c_short"),
        "novel_weighted_hist300": lambda v: novel(v, "weighted", "c_short"),
        "stack_lines": stack_lines,
        "stack_lines_up": lambda v: stack_lines(v, up_only=True),
        "stack_owner": stack_owner,
        "exception_types_new": new_exceptions,
        "vanished_templates": lambda v: vanished(v, 1),
        "vanished_frequent": lambda v: vanished(v, 20),
        "rrf_novel_template": fused,
    }
