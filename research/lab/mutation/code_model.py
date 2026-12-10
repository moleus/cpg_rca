"""Thin adapter over the team's offline/online code (no copies of their logic).

Team functions used:
- builder.load_cpg(dot, dot_parser="joern")          DOT -> networkx CPG
- builder.build_log_trie(graph, dir)                  log-template catalog + trie.json
- src.online.trie_matcher.ServiceTrieMatcher          runtime message -> log CALL ids
- src.offline.flow.EntrypointFlow(graph, 5, 50)       FLOW (per-method semantic graphs)
  .all_entrypoints() / .build(node_id)
- src.offline.finite_state_machine.LogFlowExtractor   FSM per entrypoint
  (legacy mode, and callsite_context=True)

What this file adds (missing in the team API, listed in the README):
- replay of one request's log sequence through an FSM with candidate-id sets
  (subset simulation; the online ExplicitHypothesisStore is a beam search that
  starts new chains on any start transition and has no "first rejected event"
  result for one known request);
- projection of a request onto the alphabet of one FSM and restart after a
  terminal state, so that FSMs of methods that Joern did not link still apply;
- an interprocedural "supergraph" of the FLOW semantic units (call and return
  edges) and the CFG region between two log sites;
- a label-permuted FSM (negative control).
"""

from __future__ import annotations

import dataclasses
import random
import re
import sys
import tempfile
from collections import deque
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from builder import build_log_trie, load_cpg  # noqa: E402
from src.offline.finite_state_machine import LogFlowExtractor, StaticLogFSM  # noqa: E402
from src.offline.exception_flow import base_call_id, exception_templates, with_exception_paths  # noqa: E402
from src.offline.flow import EntrypointFlow  # noqa: E402
from src.online.trie_matcher import ServiceTrieMatcher  # noqa: E402

MODULE_PREFIX = re.compile(r"^.*?<module>\.?")


def qualname(full_name: str) -> str:
    """':<module>.RetryService.execute' -> 'RetryService.execute'."""
    stripped = MODULE_PREFIX.sub("", full_name)
    return stripped or "<module>"


class FsmIndex:
    """Fast transition lookup for one StaticLogFSM."""

    def __init__(self, name: str, fsm: StaticLogFSM):
        self.name = name
        self.fsm = fsm
        self.starts = frozenset(fsm.start_states)
        self.terminals = frozenset(fsm.terminals)
        self.out: dict[str, list[tuple[str, str]]] = {}
        for t in fsm.transitions:
            self.out.setdefault(t.source_segment_id, []).append((base_call_id(t.log_call_node_id),
                                                                  t.target_segment_id))
        self.alphabet = frozenset(base_call_id(t.log_call_node_id) for t in fsm.transitions)

    def advance(self, states, cands):
        nxt, used = set(), set()
        for state in states:
            for call_id, target in self.out.get(state, ()):
                if call_id in cands:
                    nxt.add(target)
                    used.add(call_id)
        return nxt, used

    def allowed(self, states) -> set[str]:
        return {call_id for state in states for call_id, _ in self.out.get(state, ())}

    def replay(self, cand_seq, *, project=True, restart=True):
        """Return (steps, accepted, reject_index).

        steps: [(event index, used call ids, state set after)].
        With project=True, events outside this FSM's alphabet are skipped.
        With restart=True, an event that does not continue from a terminal
        state may start a new run (a repeated invocation of the method).
        """
        states, steps = set(self.starts), []
        for index, cands in enumerate(cand_seq):
            cands = cands & self.alphabet
            if not cands:
                if project:
                    continue
                return steps, False, index
            nxt, used = self.advance(states, cands)
            if not nxt and restart and states & self.terminals:
                nxt, used = self.advance(self.starts, cands)
            if not nxt:
                return steps, False, index
            states = nxt
            steps.append((index, frozenset(used), frozenset(states)))
        return steps, bool(states & self.terminals), None


def permuted_fsm(fsm: StaticLogFSM, seed: int) -> StaticLogFSM:
    """Negative control: same states and edges, log labels shuffled among transitions."""
    labels = [(t.template, t.log_call_node_id, t.method_full_name, t.method_node_id)
              for t in fsm.transitions]
    random.Random(seed).shuffle(labels)
    transitions = [
        dataclasses.replace(t, template=a, log_call_node_id=b, method_full_name=c, method_node_id=d)
        for t, (a, b, c, d) in zip(fsm.transitions, labels)
    ]
    return dataclasses.replace(fsm, transitions=transitions)


class CodeModel:
    """FSM bank, template matcher and FLOW supergraph for one program."""

    MODES = ("team", "fixed")

    def __init__(self, dot_path: Path, stmt_line: dict[int, int], *, flow_max_depth: int = 5,
                 mode: str = "team"):
        """mode='team': the team pipeline as it is. mode='fixed': the opt-in Python fixes
        (build_log_trie(python_block_args=True) and with_exception_paths for the FSM)."""
        if mode not in self.MODES:
            raise ValueError(mode)
        self.mode = mode
        self.stmt_line = stmt_line
        self.graph = load_cpg(Path(dot_path), dot_parser="joern")
        with tempfile.TemporaryDirectory() as tmp:
            self.templates, _ = build_log_trie(self.graph, Path(tmp), python_block_args=mode == "fixed")
            self.matcher = ServiceTrieMatcher(Path(tmp) / "trie.json")
        self.flow_builder = EntrypointFlow(self.graph, max_depth=flow_max_depth, max_paths=50)
        self.flows = {}
        for node_id in sorted(self.flow_builder.all_entrypoints()):
            flow = self.flow_builder.build(node_id)
            self.flows.setdefault(flow.entrypoint_full_name, flow)
        # The FSM is extracted from these flows; the FLOW region (supergraph) uses
        # the original flows in both modes, so M2f differs between modes only by templates.
        self.fsm_flows = self.flows
        if mode == "fixed":
            keep = EntrypointFlow(self.graph, max_depth=flow_max_depth, max_paths=50, prune_unreachable=False)
            self.fsm_flows = {}
            for node_id in sorted(keep.all_entrypoints()):
                flow = keep.build(node_id)
                if flow.entrypoint_full_name in self.flows and flow.entrypoint_full_name not in self.fsm_flows:
                    self.fsm_flows[flow.entrypoint_full_name] = with_exception_paths(flow, self.graph)
        self.methods = {}
        for flow in self.flows.values():
            for name, graph in flow.semantic_graphs.items():
                self.methods.setdefault(name, graph)
        self.banks: dict[str, list[FsmIndex]] = {}
        self.bank_errors: dict[str, list[str]] = {}
        self._build_supergraph()

    # ── FSM banks ───────────────────────────────────────────────────────────

    def bank(self, variant: str) -> list[FsmIndex]:
        """variant: 'legacy', 'callsite', or 'permuted:<seed>' (of legacy)."""
        if variant in self.banks:
            return self.banks[variant]
        result, errors = [], []
        if variant.startswith("permuted:"):
            seed = int(variant.split(":", 1)[1])
            result = [FsmIndex(f.name, permuted_fsm(f.fsm, seed + i))
                      for i, f in enumerate(self.bank("legacy"))]
        else:
            options = {"callsite_context": True} if variant == "callsite" else {}
            if self.mode == "fixed":
                options["resolve_root_returns"] = True
            templates = exception_templates(self.templates) if self.mode == "fixed" else self.templates
            extractor = LogFlowExtractor(templates, **options)
            for name, flow in sorted(self.fsm_flows.items()):
                try:
                    fsm = extractor.extract(flow)
                except Exception as error:  # noqa: BLE001 - report, do not hide
                    errors.append(f"{name}: {type(error).__name__}: {error}")
                    continue
                if fsm.transitions:
                    result.append(FsmIndex(name, fsm))
        self.banks[variant] = result
        self.bank_errors[variant] = errors
        return result

    @lru_cache(maxsize=None)
    def candidates(self, message: str) -> frozenset:
        return frozenset(self.matcher.match_call_node_ids(message))

    # ── FLOW supergraph ─────────────────────────────────────────────────────

    def _build_supergraph(self):
        succ: dict[tuple, set] = {}
        self.unit_of_call: dict[str, tuple] = {}
        self.unit_line: dict[tuple, int] = {}
        self.log_units: set[tuple] = set()
        template_ids = {str(t.call_node_id) for t in self.templates}

        def edge(a, b):
            succ.setdefault(a, set()).add(b)
            succ.setdefault(b, set())

        for name, graph in self.methods.items():
            for e in graph.edge_list:
                edge((name, e.source_id), (name, e.target_id))
            for unit_id, unit in graph.nodes.items():
                key = (name, unit_id)
                succ.setdefault(key, set())
                try:
                    line = int(str(unit.line).strip('"'))
                except ValueError:
                    line = None
                if line is not None and line in self.stmt_line:
                    self.unit_line[key] = self.stmt_line[line]
                for call_id in unit.call_node_ids:
                    self.unit_of_call.setdefault(str(call_id), key)
                    if str(call_id) in template_ids:
                        self.log_units.add(key)
        for name, graph in self.methods.items():
            for unit_id, unit in graph.nodes.items():
                key = (name, unit_id)
                local_next = [b for b in succ.get(key, ()) if b[0] == name]
                for callee in unit.internal_callee_full_names:
                    target = self.methods.get(callee)
                    if target is None:
                        continue
                    edge(key, (callee, target.start_node_id))
                    for ret in target.return_node_ids:
                        for nxt in local_next:
                            edge((callee, ret), nxt)
        self.all_log_units = frozenset(self.log_units)
        self.succ = succ
        self.pred: dict[tuple, set] = {node: set() for node in succ}
        for a, targets in succ.items():
            for b in targets:
                self.pred[b].add(a)

    def set_active_log_calls(self, call_ids=None) -> None:
        """Treat only these log CALL ids as log sites (None: all). Other log calls are plain statements."""
        if call_ids is None:
            self.log_units = set(self.all_log_units)
        else:
            self.log_units = {self.unit_of_call[c] for c in call_ids if c in self.unit_of_call}

    @staticmethod
    def _bfs(adjacency, sources) -> dict:
        dist = {s: 0 for s in sources if s in adjacency}
        queue = deque(dist)
        while queue:
            node = queue.popleft()
            for nxt in adjacency.get(node, ()):
                if nxt not in dist:
                    dist[nxt] = dist[node] + 1
                    queue.append(nxt)
        return dist

    @lru_cache(maxsize=None)
    def site_permutation(self, seed: int) -> dict:
        """Negative control: a seeded bijection that moves every log site to another log site's place."""
        ids = sorted(c for c in self.unit_of_call if self.unit_of_call[c] in self.log_units)
        shuffled = list(ids)
        random.Random(seed).shuffle(shuffled)
        return dict(zip(ids, shuffled))

    def region(self, last_ids, target_ids, site_map=None) -> list[int]:
        """Statement lines between the last matching log site and the diverging ones.

        Order: units on a FLOW path from a last site to a target (units that reach
        more targets first, then by distance to the nearest target), then units
        forward from the last site, then the log sites themselves, then the other
        lines of the methods involved (by line distance to the first target).
        """
        if site_map:
            last_ids = {site_map.get(c, c) for c in last_ids}
            target_ids = {site_map.get(c, c) for c in target_ids}
        last = [self.unit_of_call[c] for c in sorted(last_ids) if c in self.unit_of_call]
        targets = [self.unit_of_call[c] for c in sorted(target_ids) if c in self.unit_of_call]
        if not last and not targets:
            return []
        forward = self._bfs(self.succ, last) if last else None
        backward = [self._bfs(self.pred, [t]) for t in targets]
        keyed = []
        for node in self.succ:
            if node not in self.unit_line or node in self.log_units:
                continue
            if forward is not None and node not in forward:
                continue
            hits = [b[node] for b in backward if node in b]
            if hits:
                keyed.append(((0, -len(hits), min(hits)), node))
            elif forward is not None:
                keyed.append(((1, forward[node], 0), node))
        keyed.sort(key=lambda item: (item[0], self.unit_line[item[1]]))
        lines = [self.unit_line[node] for _, node in keyed]
        sites = [self.unit_line[n] for n in targets + last if n in self.unit_line]
        lines += sites
        anchor = sites[0] if sites else (lines[0] if lines else 0)
        methods = {n[0] for n in targets + last}
        rest = sorted(
            {self.unit_line[n] for n in self.unit_line if n[0] in methods},
            key=lambda line: (abs(line - anchor), line),
        )
        return list(dict.fromkeys(lines + rest))

    def describe(self) -> dict:
        legacy = self.bank("legacy")
        return {
            "mode": self.mode,
            "cpg_nodes": self.graph.number_of_nodes(),
            "templates": len(self.templates),
            "entrypoint_flows": sorted(self.flows),
            "flow_methods": sorted(self.methods),
            "fsm_legacy": {f.name: {"states": len(f.fsm.states), "transitions": len(f.fsm.transitions)}
                           for f in legacy},
            "fsm_errors": self.bank_errors,
            "resolved_internal_calls": sum(
                len(u.internal_callee_full_names) for g in self.methods.values() for u in g.nodes.values()),
            "log_units_in_flow": len(self.log_units),
        }
