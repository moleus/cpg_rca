"""Localization methods. Inputs: healthy run, faulty run, code artifacts. No labels.

Each method returns {"lines": {statement line: score}, "detected": bool, "info": {...}}.
A higher score means more suspicious. Lines without a score are tied at the
bottom of the ranking. Function scores are derived by the scorer as the best
score of the function's lines, the same rule for every method.

Methods
- M0_random      chance order (seeded by the mutant id only).
- M1_text_bag    count diff of masked templates; templates mapped to code by a
                 search of string literals (no graph); functions with changed log
                 sites first, lines near those sites first.
- M1s_text_seq   per request, the first diverging log event; line interval between
                 the grep sites of the last common event and the diverging events,
                 plus bodies of functions named in that interval (no graph).
- M2f_flow       same divergence, sites from the team's CPG template catalog, region
                 = statements on FLOW paths between the two sites (no FSM).
- M2_fsm         as M2f, but the last matching site and the allowed next sites come
                 from replaying the healthy prefix through the team's FSM.
- M2c_fsm_ctx    as M2 with the call-site-context FSM (callsite_context=True).
- M3_fsm_perm    M2 with a label-permuted FSM (negative control for the FSM order).
- M3b_site_perm  M2f with every log site moved to the code place of another log
                 site (negative control for the code anchoring, like graphs.relabel).
- M1u_text_unpaired  no paired healthy run: the first template or bigram never seen in
                 the healthy runs of OTHER requests; M1s line-interval region.
- M2u_flow_unpaired  same anomaly position, CPG sites, FLOW region (no FSM).
- M5_fsm_reject  only the automaton: the first event the FSM rejects in the faulty run.
- Model methods are named '<mode>:<method>', mode 'team' (pipeline as it is) or 'fixed'
  (opt-in Python fixes, see README).
- M4_sbfl        Ochiai over per-request line coverage of the faulty run, with
                 "request log differs from the healthy run" as the failing verdict.
                 Needs instrumentation; production logs do not have it (upper bound).
"""

from __future__ import annotations

import ast
import hashlib
import io
import math
import random
import re
import time
import tokenize
from collections import Counter, defaultdict
from functools import lru_cache

RRF_K = 10
MASK = [
    re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"),
    re.compile(r"\b[0-9a-fA-F]{16,}\b"),
    re.compile(r"\d+"),
]
CALL_NAME = re.compile(r"\b([A-Za-z_]\w*)\s*\(")


def mask(message: str) -> str:
    for regex in MASK:
        message = regex.sub("<*>", message)
    return re.sub(r"\s+", " ", message).strip()


def sequences(payload: dict) -> dict[str, list[str]]:
    seqs: dict[str, list[str]] = defaultdict(list)
    for record in payload["records"]:
        seqs[record["rid"]].append(f'{record["level"]} {record["message"]}')
    return seqs


def message_of(event: str) -> str:
    return event.split(" ", 1)[1] if " " in event else event


def first_divergence(healthy: list[str], faulty: list[str]):
    index = 0
    while index < len(healthy) and index < len(faulty) and healthy[index] == faulty[index]:
        index += 1
    if index == len(healthy) == len(faulty):
        return None
    return index


def divergences(healthy_payload: dict, faulty_payload: dict):
    """Yield (rid, healthy events, faulty events, first diverging index)."""
    healthy, faulty = sequences(healthy_payload), sequences(faulty_payload)
    for rid in sorted(set(healthy) | set(faulty)):
        h, f = healthy.get(rid, []), faulty.get(rid, [])
        index = first_divergence(h, f)
        if index is not None:
            yield rid, h, f, index


def rrf(ranked_lists) -> dict[int, float]:
    scores: dict[int, float] = defaultdict(float)
    for weight, ranked in ranked_lists:
        for position, line in enumerate(ranked):
            scores[line] += weight / (RRF_K + position)
    return dict(scores)


# ── source search (text baselines) ─────────────────────────────────────────


class SourceIndex:
    """String literals and function spans of the source; what grep and an IDE outline give."""

    def __init__(self, program):
        self.program = program
        self.literals: list[tuple[int, str]] = []
        tokens = tokenize.generate_tokens(io.StringIO(program.source).readline)
        for token in tokens:
            if token.type != tokenize.STRING:
                continue
            try:
                value = ast.literal_eval(token.string)
            except (ValueError, SyntaxError):
                continue
            if isinstance(value, str):
                self.literals.append((token.start[0], value.lower()))
        self.lines_of: dict[str, list[int]] = defaultdict(list)
        for line in program.universe:
            self.lines_of[program.function_of[line]].append(line)
        self.short_names: dict[str, list[str]] = defaultdict(list)
        for name in program.function_names:
            self.short_names[name.rsplit(".", 1)[-1]].append(name)
        self.source_lines = program.source.splitlines()

    def sites(self, message: str) -> list[int]:
        """Statement lines whose string literal contains the longest static part of the message."""
        parts = [p.strip(" ,:;.") for p in mask(message).lower().split("<*>")]
        parts = [p for p in parts if p]
        if not parts:
            return []
        needle = max(parts, key=len)
        lines = {self.program.stmt_line[line] for line, text in self.literals
                 if needle in text and line in self.program.stmt_line}
        return sorted(lines)

    def function(self, line: int) -> str:
        return self.program.function_of[line]

    def callees_in(self, lines) -> list[str]:
        names = []
        for line in lines:
            text = self.source_lines[line - 1] if 0 < line <= len(self.source_lines) else ""
            for short in CALL_NAME.findall(text):
                names.extend(self.short_names.get(short, []))
        return list(dict.fromkeys(names))


def m0_random(mid: str, program) -> dict:
    rng = random.Random(int(hashlib.sha256(mid.encode()).hexdigest()[:16], 16))
    lines = list(program.universe)
    rng.shuffle(lines)
    return {"lines": {line: float(len(lines) - i) for i, line in enumerate(lines)},
            "detected": True, "info": {}}


def m1_text_bag(healthy, faulty, index: SourceIndex) -> dict:
    count_h = Counter(mask(r["message"]) for r in healthy["records"])
    count_f = Counter(mask(r["message"]) for r in faulty["records"])
    weights: dict[int, float] = defaultdict(float)
    changed = 0
    for template in set(count_h) | set(count_f):
        a, b = count_h.get(template, 0), count_f.get(template, 0)
        if a == b:
            continue
        changed += 1
        for site in index.sites(template):
            weights[site] += abs(a - b) / max(a, b)
    if not weights:
        return {"lines": {}, "detected": False, "info": {"changed_templates": changed}}
    by_function: dict[str, float] = defaultdict(float)
    for site, weight in weights.items():
        by_function[index.function(site)] += weight
    order = sorted(by_function, key=lambda f: (-by_function[f], f))
    scores = {}
    for rank, function in enumerate(order):
        sites = [s for s in weights if index.function(s) == function]
        for line in index.lines_of[function]:
            closeness = max(1.0 / (1 + abs(line - s)) for s in sites)
            scores[line] = (len(order) - rank) + 0.5 * closeness
    return {"lines": scores, "detected": True,
            "info": {"changed_templates": changed, "functions": order[:5]}}


def _interval_region(index: SourceIndex, last_sites, target_sites) -> list[int]:
    ranked: list[int] = []
    for target in target_sites:
        function = index.function(target)
        same = [s for s in last_sites if index.function(s) == function]
        lines = index.lines_of[function]
        if same:
            last = min(same, key=lambda s: abs(s - target))
            low, high = sorted((last, target))
            between = [line for line in lines if low < line < high]
        else:
            between = [line for line in lines if line < target]
        between.sort(key=lambda line: (abs(target - line), line))
        callees = [line for name in index.callees_in(between) for line in index.lines_of[name]]
        ranked += between + callees
    if not target_sites:
        for last in last_sites:
            lines = index.lines_of[index.function(last)]
            ranked += sorted((line for line in lines if line > last), key=lambda line: line - last)
    ranked += list(target_sites) + list(last_sites)
    anchor = (list(target_sites) + list(last_sites))[0]
    for function in dict.fromkeys(index.function(s) for s in list(target_sites) + list(last_sites)):
        ranked += sorted(index.lines_of[function], key=lambda line: (abs(line - anchor), line))
    return list(dict.fromkeys(ranked))


def m1s_text_seq(healthy, faulty, index: SourceIndex) -> dict:
    groups: Counter = Counter()
    for _rid, h, f, i in divergences(healthy, faulty):
        last = tuple(index.sites(message_of(h[i - 1]))) if i > 0 else ()
        targets = []
        for seq in (f, h):
            if i < len(seq):
                targets += index.sites(message_of(seq[i]))
        targets = tuple(dict.fromkeys(targets))
        if last or targets:
            groups[(last, targets)] += 1
    ranked = [(count, _interval_region(index, last, targets)) for (last, targets), count in groups.items()]
    scores = rrf(ranked)
    return {"lines": scores, "detected": bool(scores), "info": {"divergence_groups": len(groups)}}


# ── FSM / FLOW methods ─────────────────────────────────────────────────────


def cand_seq(model, events) -> tuple:
    return tuple(model.candidates(message_of(e)) for e in events)


@lru_cache(maxsize=200_000)
def best_fsm(model, variant, events: tuple):
    """The FSM of the bank that explains most events of this (healthy) request."""
    cands = cand_seq(model, events)
    best, best_key = None, None
    for fsm in model.bank(variant):
        steps, accepted, _ = fsm.replay(cands)
        key = (len(steps), accepted, -len(fsm.fsm.states), fsm.name)
        if steps and (best_key is None or key > best_key):
            best, best_key = fsm, key
    return best


@lru_cache(maxsize=200_000)
def strictly_accepted(model, variant, events: tuple) -> bool:
    """Full acceptance (no skipped event, ends in a terminal state) by some FSM of the bank."""
    cands = cand_seq(model, events)
    return any(fsm.replay(cands, project=False, restart=False)[1] for fsm in model.bank(variant))


def m2_fsm(healthy, faulty, model, variant: str | None, site_seed: int | None = None) -> dict:
    """variant None -> M2f (no FSM); otherwise the FSM bank variant name.

    site_seed: negative control; every log site is moved to the code place of another one.
    """
    site_map = model.site_permutation(site_seed) if site_seed is not None else None
    bank = model.bank(variant) if variant else None
    groups: Counter = Counter()
    resolved = 0
    for _rid, h, f, i in divergences(healthy, faulty):
        cand_h = [model.candidates(message_of(e)) for e in h]
        cand_f = [model.candidates(message_of(e)) for e in f]
        if bank is None:
            last = set(cand_h[i - 1]) if i > 0 else set()
            targets = set()
            for cands, seq in ((cand_f, f), (cand_h, h)):
                if i < len(seq):
                    targets |= cands[i]
        else:
            fsm = best_fsm(model, variant, tuple(h))
            last, states = set(), None
            if fsm is not None:
                steps, _, _ = fsm.replay(cand_h[:i])
                if steps:
                    _, used, states = steps[-1]
                    last = set(used)
                    resolved += 1
                else:
                    states = fsm.starts
            targets = set()
            for cands, seq in ((cand_f, f), (cand_h, h)):
                if i < len(seq):
                    allowed = cands[i] & fsm.allowed(states) if fsm is not None else set()
                    targets |= allowed or cands[i]
        if last or targets:
            groups[(tuple(sorted(last)), tuple(sorted(targets)))] += 1
    ranked = [(count, model.region(set(last), set(targets), site_map))
              for (last, targets), count in groups.items()]
    scores = rrf(ranked)
    info = {"divergence_groups": len(groups)}
    if bank is not None:
        info["fsm_resolved_requests"] = resolved
    return {"lines": scores, "detected": bool(scores), "info": info}


def fsm_flags(healthy, faulty, model, variant="legacy") -> dict:
    """Baseline-free detection: faulty requests that no FSM of the bank accepts in full."""
    hs, fs = sequences(healthy), sequences(faulty)
    flagged = 0
    for rid in sorted(set(hs) | set(fs)):
        h_ok = strictly_accepted(model, variant, tuple(hs.get(rid, [])))
        f_ok = strictly_accepted(model, variant, tuple(fs.get(rid, [])))
        if h_ok and not f_ok:
            flagged += 1
    return {"requests_flagged": flagged}


def healthy_acceptance(healthy, model, variant="legacy") -> dict:
    seqs = sequences(healthy)
    accepted = sum(strictly_accepted(model, variant, tuple(s)) for s in seqs.values())
    records = [message_of(e) for s in seqs.values() for e in s]
    matched = sum(bool(model.candidates(m)) for m in records)
    unique = sum(len(model.candidates(m)) == 1 for m in records)
    return {"requests": len(seqs), "accepted": accepted,
            "records": len(records), "records_matched": matched, "records_unique_site": unique}


def m4_sbfl(healthy, faulty, program) -> dict:
    hs, fs = sequences(healthy), sequences(faulty)
    failing = {rid for rid in set(hs) | set(fs) if hs.get(rid, []) != fs.get(rid, [])}
    total_failed = len(failing)
    ef: Counter = Counter()
    ep: Counter = Counter()
    for rid, lines in faulty["coverage"].items():
        stmts = {program.stmt_line[line] for line in lines if line in program.stmt_line}
        for line in stmts:
            (ef if rid in failing else ep)[line] += 1
    scores = {}
    for line in program.universe:
        denominator = math.sqrt(total_failed * (ef[line] + ep[line]))
        scores[line] = ef[line] / denominator if denominator else 0.0
    return {"lines": scores, "detected": any(v > 0 for v in scores.values()),
            "info": {"failing_requests": total_failed}}


# ── unpaired methods: no healthy run of the SAME request ───────────────────
#
# In production there is no paired healthy replay of a request. M1u/M2u learn
# what is normal from the healthy runs of OTHER requests (leave the request
# out); M5 uses only the automaton.

BEGIN, END = "<begin>", "<end>"
_CORPUS: dict = {}


def _items(templates: list[str]) -> set:
    seq = [BEGIN] + templates + [END]
    return set(templates) | {(a, b) for a, b in zip(seq, seq[1:])}


def _corpus(healthy):
    key = id(healthy)
    if key not in _CORPUS:
        own = {rid: _items([mask(message_of(e)) for e in seq]) for rid, seq in sequences(healthy).items()}
        count = Counter(item for items in own.values() for item in items)
        _CORPUS.clear()
        _CORPUS[key] = (own, count)
    return _CORPUS[key]


def unpaired_anomaly(healthy, rid: str, events: list[str]):
    """First position whose template or bigram never occurs in the healthy runs of other requests.

    Returns None (no anomaly) or i in [0, len(events)]; i == len(events) means an unseen end.
    """
    own, count = _corpus(healthy)
    mine = own.get(rid, set())

    def seen(item):
        return count.get(item, 0) - (item in mine) > 0

    templates = [mask(message_of(e)) for e in events]
    previous = BEGIN
    for i, template in enumerate(templates):
        if not seen(template) or not seen((previous, template)):
            return i
        previous = template
    if not seen((previous, END)):
        return len(templates)
    return None


def m1u_text_unpaired(healthy, faulty, index: SourceIndex) -> dict:
    groups: Counter = Counter()
    for rid, events in sequences(faulty).items():
        i = unpaired_anomaly(healthy, rid, events)
        if i is None:
            continue
        last = tuple(index.sites(message_of(events[i - 1]))) if i > 0 else ()
        targets = tuple(index.sites(message_of(events[i]))) if i < len(events) else ()
        if last or targets:
            groups[(last, targets)] += 1
    scores = rrf([(n, _interval_region(index, last, targets)) for (last, targets), n in groups.items()])
    return {"lines": scores, "detected": bool(scores), "info": {"anomaly_groups": len(groups)}}


def m2u_flow_unpaired(healthy, faulty, model) -> dict:
    groups: Counter = Counter()
    for rid, events in sequences(faulty).items():
        i = unpaired_anomaly(healthy, rid, events)
        if i is None:
            continue
        last = model.candidates(message_of(events[i - 1])) if i > 0 else frozenset()
        targets = model.candidates(message_of(events[i])) if i < len(events) else frozenset()
        if last or targets:
            groups[(tuple(sorted(last)), tuple(sorted(targets)))] += 1
    scores = rrf([(n, model.region(set(last), set(targets))) for (last, targets), n in groups.items()])
    return {"lines": scores, "detected": bool(scores), "info": {"anomaly_groups": len(groups)}}


@lru_cache(maxsize=200_000)
def fsm_verdict(model, variant, events: tuple):
    """Full replay through the best FSM of the bank: (accepted, steps, reject index, fsm)."""
    cands = cand_seq(model, events)
    best = None
    for fsm in model.bank(variant):
        steps, accepted, reject = fsm.replay(cands, project=False, restart=False)
        key = (accepted, len(steps), fsm.name)
        if best is None or key > best[0]:
            best = (key, accepted, steps, reject, fsm)
    if best is None:
        return False, [], 0, None
    return best[1], best[2], best[3], best[4]


def m5_fsm_reject(faulty, model, variant="legacy") -> dict:
    """Only the automaton: per faulty request, the first event the FSM rejects defines the region."""
    groups: Counter = Counter()
    rejected = 0
    faulty_seqs = sequences(faulty)
    for rid in sorted(set(faulty_seqs) | set(faulty.get("results", {}))):
        events = faulty_seqs.get(rid, [])
        accepted, steps, reject, fsm = fsm_verdict(model, variant, tuple(events))
        if accepted or fsm is None:
            continue
        rejected += 1
        last, states = (set(steps[-1][1]), steps[-1][2]) if steps else (set(), fsm.starts)
        expected = fsm.allowed(states)
        if reject is None:  # the request ended in a non-terminal state: an expected log is missing
            targets = expected
        else:
            targets = set(model.candidates(message_of(events[reject]))) or expected
        if last or targets:
            groups[(tuple(sorted(last)), tuple(sorted(targets)))] += 1
    scores = rrf([(n, model.region(set(last), set(targets))) for (last, targets), n in groups.items()])
    return {"lines": scores, "detected": bool(scores),
            "info": {"rejected_requests": rejected, "groups": len(groups)}}


def detection(healthy, faulty, model=None, variant="legacy") -> dict:
    """Per mutant: requests flagged without a paired healthy run (FSM and unpaired text)."""
    hs, fs = sequences(healthy), sequences(faulty)
    out = {"text_unpaired_flagged": sum(unpaired_anomaly(healthy, rid, ev) is not None for rid, ev in fs.items())}
    if model is not None:
        out["fsm_rejected"] = sum(not fsm_verdict(model, variant, tuple(fs.get(rid, [])))[0]
                                  for rid in set(hs) | set(fs))
        out["fsm_flagged"] = sum(
            1 for rid in set(hs) | set(fs)
            if strictly_accepted(model, variant, tuple(hs.get(rid, [])))
            and not strictly_accepted(model, variant, tuple(fs.get(rid, []))))
    return out


def false_alarms(healthy, model=None, variant="legacy") -> dict:
    seqs = sequences(healthy)
    out = {"requests": len(seqs),
           "text_unpaired": sum(unpaired_anomaly(healthy, rid, ev) is not None for rid, ev in seqs.items())}
    if model is not None:
        out["fsm"] = sum(not strictly_accepted(model, variant, tuple(ev)) for ev in seqs.values())
    return out


TEXT_METHODS = ("M0_random", "M1_text_bag", "M1s_text_seq", "M1u_text_unpaired", "M4_sbfl")
MODEL_METHODS = ("M2f_flow", "M2_fsm", "M2c_fsm_ctx", "M3_fsm_perm", "M3b_site_perm",
                 "M2u_flow_unpaired", "M5_fsm_reject")


def localize_all(mid, healthy, faulty, program, index, models, perm_seed=7) -> dict:
    """models: {mode: CodeModel}; model methods are named '<mode>:<method>'."""
    jobs = {
        "M0_random": lambda: m0_random(mid, program),
        "M1_text_bag": lambda: m1_text_bag(healthy, faulty, index),
        "M1s_text_seq": lambda: m1s_text_seq(healthy, faulty, index),
        "M1u_text_unpaired": lambda: m1u_text_unpaired(healthy, faulty, index),
        "M4_sbfl": lambda: m4_sbfl(healthy, faulty, program),
    }
    for mode, model in (models or {}).items():
        jobs.update({
            f"{mode}:M2f_flow": lambda m=model: m2_fsm(healthy, faulty, m, None),
            f"{mode}:M2_fsm": lambda m=model: m2_fsm(healthy, faulty, m, "legacy"),
            f"{mode}:M3_fsm_perm": lambda m=model: m2_fsm(healthy, faulty, m, f"permuted:{perm_seed}"),
            f"{mode}:M3b_site_perm": lambda m=model: m2_fsm(healthy, faulty, m, None, site_seed=perm_seed),
            f"{mode}:M2u_flow_unpaired": lambda m=model: m2u_flow_unpaired(healthy, faulty, m),
            f"{mode}:M5_fsm_reject": lambda m=model: m5_fsm_reject(faulty, m),
        })
        if model.bank("callsite"):  # empty when the build failed or hit its time limit
            jobs[f"{mode}:M2c_fsm_ctx"] = lambda m=model: m2_fsm(healthy, faulty, m, "callsite")
    out = {}
    for name, job in jobs.items():
        started = time.perf_counter()
        out[name] = job()
        out[name]["info"]["seconds"] = round(time.perf_counter() - started, 4)
    return out
