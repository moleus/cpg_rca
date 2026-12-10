"""Why does the team FSM reject healthy requests? A cause table for one subject.

Two replays of every healthy request through the FSM bank (full acceptance:
no skipped event, end in a terminal state, no restart):
- "trie":   records mapped to log sites with the team's template catalog
            (what production would do);
- "oracle": records mapped to the TRUE log CALL of their source line (hidden
            runner oracle; falls back to a search of string literals when the
            payload has no "sites"). This separates template defects from FSM
            structure defects.

Causes (decided from the source AST at the rejected event, never from labels):
- format_arg_template: the log argument is "...{}".format(x); Joern lowers it to
  a BLOCK argument, src/offline/log.py:_arg_nodes skips BLOCK children, and
  the template is then built from reaching definitions of the logger receiver,
  that is, from literals of OTHER log calls;
- f_string / percent_style: other Python formatting forms (not in shopflow);
- duplicate_template: one message matches more than one log site;
- raise_falls_through_cross_method / _same_method: a log is followed by
  `raise`; Joern 4.0.478 Python CFG continues after `raise` to the next
  statement, so the FSM has no path to the handler (often in the caller);
- handler_only_from_try_end: the rejected log is in an `except` body; the
  Joern Python CFG enters a handler only from the END of the try body, not from
  the calls inside it that raise;
- ends_not_terminal, other.
Interleaving does not apply (records are grouped by request id) and restart
after a terminal state is not used in full acceptance.
"""

from __future__ import annotations

import argparse
import ast
import json
from collections import Counter, defaultdict
from pathlib import Path

from research.lab.mutation.localize import SourceIndex, message_of, sequences
from research.lab.mutation.mutate import is_log_call

LOG_NAMES = {"info", "warning", "warn", "error", "debug", "critical", "exception"}


def _clean(value) -> str:
    return str(value).strip().strip('"')


class SourceFacts:
    def __init__(self, program):
        self.program = program
        self.log_call_at: dict[int, ast.Call] = {}
        self.stmt_at: dict[int, ast.stmt] = {}
        for node in ast.walk(program.tree):
            if is_log_call(node):
                self.log_call_at.setdefault(node.lineno, node)
            if isinstance(node, ast.stmt):
                self.stmt_at.setdefault(node.lineno, node)

    def log_form(self, line: int) -> str:
        call = self.log_call_at.get(line)
        if call is None or not call.args:
            return "other"
        arg = call.args[0]
        if (isinstance(arg, ast.Call) and isinstance(arg.func, ast.Attribute)
                and arg.func.attr == "format"):
            return "format_arg_template"
        if isinstance(arg, ast.JoinedStr):
            return "f_string"
        if isinstance(arg, ast.BinOp) and isinstance(arg.op, ast.Mod) or len(call.args) > 1:
            return "percent_style"
        return "other"

    def followed_by_raise(self, line: int) -> bool:
        """The log statement at `line` is followed by `raise` in its block."""
        stmt = self.stmt_at.get(line)
        parent = self.program.parents.get(stmt)
        for field in ("body", "orelse", "finalbody", "handlers"):
            block = getattr(parent, field, None)
            if isinstance(block, list) and stmt in block:
                rest = block[block.index(stmt) + 1:]
                return any(isinstance(s, ast.Raise) for s in rest)
        return False

    def in_handler(self, line: int) -> bool:
        node = self.stmt_at.get(line)
        while node is not None:
            if isinstance(node, ast.ExceptHandler):
                return True
            node = self.program.parents.get(node)
        return False


def oracle_sites(model, payload, index: SourceIndex):
    """Per record: frozenset of the true log CALL ids (by source line)."""
    by_line: dict[int, set] = defaultdict(set)
    for t in model.templates:
        node = model.graph.nodes[t.call_node_id]
        if _clean(node.get("NAME", "")).lower() in LOG_NAMES:
            by_line[int(_clean(node.get("LINE_NUMBER", "0")) or 0)].add(str(t.call_node_id))
    sites = payload.get("sites")
    result = []
    for i, record in enumerate(payload["records"]):
        lines = [sites[i]] if sites and sites[i] is not None else (
            [] if sites else index.sites(record["message"]))
        result.append((frozenset(c for line in lines for c in by_line.get(line, ())), lines))
    return result


def _replay(bank, cands):
    best = None
    for fsm in bank:
        steps, accepted, reject = fsm.replay(cands, project=False, restart=False)
        key = (accepted, len(steps), fsm.name)
        if best is None or key > best[0]:
            best = (key, fsm, steps, accepted, reject)
    return best


def diagnose(program, model, healthy, variant="legacy") -> dict:
    index = SourceIndex(program)
    facts = SourceFacts(program)
    bank = model.bank(variant)
    oracle = oracle_sites(model, healthy, index)
    template_of = {str(t.call_node_id): t.raw_template for t in model.templates}
    line_of = {str(t.call_node_id): _clean(model.graph.nodes[t.call_node_id].get("LINE_NUMBER", ""))
               for t in model.templates}

    records = Counter()
    examples: dict = {}

    def example(cause, text):
        examples.setdefault(cause, [])
        if len(examples[cause]) < 2 and text not in examples[cause]:
            examples[cause].append(text)

    per_request_oracle = defaultdict(list)
    per_request_trie = defaultdict(list)
    per_request_lines = defaultdict(list)
    for (true_ids, lines), record in zip(oracle, healthy["records"]):
        message = record["message"]
        cands = model.candidates(message)
        rid = record["rid"]
        per_request_trie[rid].append(cands)
        per_request_oracle[rid].append(true_ids)
        per_request_lines[rid].append((lines[0] if lines else None, message))
        line = lines[0] if lines else None
        if not true_ids:
            continue
        if not cands:
            cause = facts.log_form(line) if line else "other"
            records[("unmatched", cause)] += 1
            tid = sorted(true_ids)[0]
            example(("unmatched", cause), f"line {line}: message {message!r}, CPG template "
                                          f"{template_of.get(tid)!r}")
        elif not (cands & true_ids):
            records[("wrong_site", facts.log_form(line))] += 1
            example(("wrong_site", facts.log_form(line)), f"line {line}: message {message!r} matched lines "
                    f"{sorted(line_of[c] for c in cands)}")
        elif len(cands) > 1:
            others = sorted(c for c in cands if c not in true_ids)
            cause = "duplicate_template"
            for other in others:
                ol = int(line_of.get(other) or 0)
                if ol and facts.log_form(ol) != "other":
                    cause = f"duplicate_template({facts.log_form(ol)} at line {ol})"
            records[("ambiguous", cause)] += 1
            example(("ambiguous", cause), f"line {line}: message {message!r} also matches line(s) "
                    f"{[line_of[o] for o in others]} with template {[template_of[o] for o in others]}")

    requests = Counter()
    accepted = {"trie": 0, "oracle": 0}
    for rid in sorted(per_request_oracle):
        trie_ok = _replay(bank, per_request_trie[rid])[3] if bank else False
        key, fsm, steps, ok, reject = _replay(bank, per_request_oracle[rid]) if bank else ((), None, [], False, 0)
        accepted["trie"] += trie_ok
        accepted["oracle"] += ok
        lines = per_request_lines[rid]
        if ok:
            if not trie_ok:
                first_bad = next((i for i, c in enumerate(per_request_trie[rid])
                                  if not (c & per_request_oracle[rid][i]) or len(c) > 1), None)
                line, message = lines[first_bad] if first_bad is not None else (None, "")
                cause = f"template:{facts.log_form(line) if line else 'other'}"
                requests[cause] += 1
                example(("request", cause), f"{rid}: first wrong record line {line} {message!r}")
            continue
        if reject is None:
            cause = "ends_not_terminal"
            detail = f"{rid}: ends after line {lines[-1][0] if lines else None}"
        else:
            prev_line = lines[reject - 1][0] if reject > 0 else None
            line, message = lines[reject]
            states = steps[-1][2] if steps else fsm.starts
            allowed = sorted({line_of.get(c, "?") for s in states for c, _ in fsm.out.get(s, ())},
                             key=lambda v: int(v) if str(v).isdigit() else 0)
            if prev_line and facts.followed_by_raise(prev_line):
                same = program.function_of.get(program.stmt_line.get(prev_line)) == \
                    program.function_of.get(program.stmt_line.get(line))
                cause = "raise_falls_through_" + ("same_method" if same else "cross_method")
            elif line and facts.in_handler(line):
                cause = "handler_only_from_try_end"
            else:
                cause = "other"
            detail = (f"{rid}: after line {prev_line} {lines[reject - 1][1] if reject else ''!r} the FSM "
                      f"allows lines {allowed}, observed line {line} {message!r}")
        requests[cause] += 1
        example(("request", cause), detail)
    return {"requests": len(per_request_oracle), "accepted": accepted,
            "records": len(healthy["records"]),
            "rejected_requests_by_cause": dict(requests),
            "records_by_cause": {f"{k[0]}:{k[1]}": v for k, v in records.items()},
            "examples": {f"{k[0]}:{k[1]}": v for k, v in examples.items()}}


def render(result: dict, mode: str = "team") -> str:
    out = [f"### FSM ({mode} mode) vs healthy run: causes", "",
           f"Healthy requests fully accepted: {result['accepted']['trie']}/{result['requests']} with the "
           f"team template matcher, {result['accepted']['oracle']}/{result['requests']} with the true log "
           f"site of each record (oracle). Requests rejected with oracle sites have an FSM structure cause; "
           f"requests accepted only with oracle sites have a template cause.", "",
           "| cause | rejected requests | records | minimal example |", "|---|---|---|---|"]
    rows = defaultdict(lambda: [0, 0, []])
    for cause, n in result["rejected_requests_by_cause"].items():
        rows[cause][0] += n
        rows[cause][2] += result["examples"].get(f"request:{cause}", [])
    for cause, n in result["records_by_cause"].items():
        rows[cause][1] += n
        rows[cause][2] += result["examples"].get(cause, [])
    for cause, (req, rec, ex) in sorted(rows.items(), key=lambda kv: (-kv[1][0], -kv[1][1])):
        text = "<br>".join(e.replace("|", "/") for e in ex[:2])
        out.append(f"| {cause} | {req} | {rec} | {text} |")
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--subject", required=True)
    parser.add_argument("--dot", type=Path, required=True)
    parser.add_argument("--healthy", type=Path, required=True, help="healthy.json of an experiment run")
    parser.add_argument("--out", type=Path)
    parser.add_argument("--mode", choices=("team", "fixed"), default="team")
    args = parser.parse_args(argv)
    from research.lab.mutation.code_model import CodeModel
    from research.lab.mutation.experiment import ROOT, SUBJECTS
    from research.lab.mutation.mutate import Program
    spec = SUBJECTS[args.subject]
    program = Program((ROOT / spec["source"]).read_text(), spec["targets"], spec["module_constants"])
    model = CodeModel(args.dot, program.stmt_line, mode=args.mode)
    result = diagnose(program, model, json.loads(args.healthy.read_text()))
    text = render(result, args.mode)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "fsm_diagnosis.json").write_text(json.dumps(result, indent=1))
        (args.out / "fsm_diagnosis.md").write_text(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
