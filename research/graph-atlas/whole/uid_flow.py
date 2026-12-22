"""Path-sensitive intraprocedural slice for the four pinned UID witnesses only."""

from collections import defaultdict
from pathlib import Path
import re
import sys

from whole.native_check import read
from whole.native_graph import syntax
from whole.native_sources import read_blob
from whole.native_syntax import parser
from whole.uid_graph import PATHS, save

HIGH = "highOrderBits"
ARGS = {"monNodeId", "monProcessId", "monProcessType", "monZoneId", "lnxOsPid", "lnxOsTid"}
CHAIN = ARGS | {HIGH, "pidBits", "rtnCode", "lastGeneratedUID", "tempLastGeneratedUID", "uniqueValue"}
MODES = ("success", "failure", "bypass")


def descendants(node):
    stack = [node]
    while stack:
        n = stack.pop()
        yield n
        stack.extend(reversed(n.named_children))


def line(n):
    return n.start_point.row + 1


def normalized(raw):
    # A diagnostic control, not a reconstruction of actual preprocessor state.
    return re.sub(rb"(?<=static )THREAD_P\b", b" " * 8, raw)


def rhs_map(body):
    result = {}
    for n in descendants(body):
        if n.type in ("assignment_expression", "init_declarator"):
            a, b = ("left", "right") if n.type == "assignment_expression" else ("declarator", "value")
            left, right = n.child_by_field_name(a), n.child_by_field_name(b)
            if left and right and left.text.decode() in CHAIN:
                key = (line(left), left.text.decode())
                assert key not in result
                result[key] = right
    return result


def definition(state, target, refs, weak=False):
    state[target] = (state.get(target, set()) if weak else set()) | set(refs)


def lookup(data, **criteria):
    matches = [r for r in data if all(r[k] == v for k, v in criteria.items())]
    assert len(matches) == 1, (criteria, len(matches))
    return matches[0]


def probe(w, records, scratch):
    version, fn = w["version"], w["function"]
    prefix = dict(version=version, function=fn)
    rows = [r for r in records if r["version"] == version and r["function"] == fn]
    raw = read_blob(scratch / "blobs", w["blob"])
    nodes, _ = syntax(scratch, w["blob"], "cpp")
    origin = parser("cpp").parse(raw).root_node
    control = parser("cpp").parse(normalized(raw)).root_node
    start, stop = int(w["start"]), int(w["return"])
    high = int(w["high_decl"])
    fast = fn.endswith("Fast")
    bodies = []
    for root in (origin, control):
        body, = (n.child_by_field_name("body") for n in root.named_children
                 if n.type == "function_definition" and line(n) == start-1)
        bodies.append(body)
        assert any(n.type == "return_statement" and line(n) == stop for n in body.named_children)
    old, body = bodies
    decl, = (s for s in old.named_children if line(s) == high)
    fixed, = (s for s in body.named_children if line(s) == high)
    assert decl.type == fixed.type == "declaration" and not fixed.has_error
    assert b"THREAD_P" in decl.text and b"highOrderBits" in decl.text
    diag = " ".join("missing" if n.is_missing else "error" for n in descendants(decl)
                    if n.is_missing or n.is_error)
    if not diag and decl.has_error:
        diag = "missing" if any(n.is_missing for n in all_children(decl)) else "residual"
    high_refs = [r for r in rows if r["name"] == HIGH]
    init = lookup(high_refs, kind="init")
    declared = init["dst"]
    original = nodes[int(declared.split(".")[1])]
    assert original[0] == "local" and original[4] == high and original[6:8] == [HIGH, 1]
    for r in high_refs:
        assert r["state"] in ("lexical", "init")
        assert (r["src"] if r["kind"] == "read" else r["dst"]) == declared
    evidence = dict(**prefix, declaration=declared, line=high, raw_diagnostic=diag,
                    control_clean=1, initial=init["edge"],
                    reads=sum(r["kind"] == "read" for r in high_refs),
                    writes=sum(r["kind"] == "write" for r in high_refs),
                    last_time_unknown=sum(r["state"] == "unknown" and r["name"] == "lastTime" for r in rows))
    expressions = rhs_map(body)
    assert set(expressions) == {(int(r["line"]), r["name"]) for r in rows
                                if r["name"] in CHAIN and r["kind"] in ("init", "write")}
    indexed = defaultdict(list)
    for r in rows:
        indexed[int(r["line"])].append(r)
    first, last = int(w["call_first"]), int(w["call_last"])
    call = lookup(indexed[first], kind="call", name="msg_mon_get_my_info")
    address = {n.text[1:].decode(): line(n) for n in descendants(expressions[first, "rtnCode"])
               if n.type == "pointer_expression" and n.text.startswith(b"&")}
    assert set(address) == ARGS and address["monNodeId"] == first and address["lnxOsTid"] == last
    guard = int(w["guard"])
    conditional, = (n for n in body.named_children if n.type == "if_statement" and line(n) == guard)
    end_init = conditional.child_by_field_name("consequence").end_point.row + 1
    failure, = (n for n in descendants(conditional.child_by_field_name("consequence"))
                if n.type == "if_statement" and line(n) > last)
    fallback = failure.child_by_field_name("consequence")
    stores = list(map(int, w["store"].split()))
    # These loops only compute the clock part. No tracked UID definition may be hidden in one.
    for loop in (n for n in descendants(body) if n.type == "while_statement"):
        assert not rhs_map(loop)
    if not fast:
        branch, = (n for n in body.named_children if n.type == "if_statement" and line(n) > end_init)
        assert line(branch.child_by_field_name("consequence")) == stores[0]
        assert any(line(x) == stores[1] for x in descendants(branch.child_by_field_name("alternative")))
    edges = []

    def add(mode, rel, a, b, pos, symbol, status):
        assert a and b
        edges.append(dict(**prefix, id=f"{version}:{fn}:D{len(edges)+1}", mode=mode, relation=rel,
                          src=a, dst=b, line=pos, variable=symbol, status=status, native_edge="absent"))

    for (pos, symbol), expr in sorted(expressions.items()):
        r = lookup(indexed[pos], kind="init" if expr.parent.type == "init_declarator" else "write", name=symbol)
        source = f"rhs@{expr.start_byte}-{expr.end_byte}"
        add("syntax", "rhs_to_lhs", source, r["occurrence"], pos, symbol, "syntax")
        for t in indexed[pos]:
            if t["kind"] not in ("read", "call") or t["name"] in address and first <= pos <= last:
                continue
            n = nodes[int(t["occurrence"].split(".")[1])]
            assert expr.start_byte <= n[2] < expr.end_byte
            add("syntax", "operand", t["occurrence"], source, pos, t["name"], "syntax")
    for symbol, pos in sorted(address.items()):
        arg = lookup(indexed[pos], kind="read", name=symbol)
        add("syntax", "address_argument", arg["occurrence"], call["occurrence"], pos, symbol, "syntax")
        add("syntax", "may_write", call["occurrence"], "out:"+symbol, pos, symbol, "possible")
    ret = lookup(indexed[stop], kind="read")
    add("syntax", "return_value", ret["occurrence"], f"return@{stop}", stop, ret["name"], "syntax")
    for mode in MODES:
        state = {}
        for pos in sorted(indexed):
            if guard < pos <= end_init and mode == "bypass":
                continue
            if line(fallback) <= pos <= fallback.end_point.row+1 and mode != "failure":
                continue
            if first <= pos <= last and pos != first:
                continue
            records_here = [t for t in indexed[pos] if t["name"] in CHAIN]
            for t in records_here:
                name = t["name"]
                if t["kind"] != "read" or first <= pos <= last:
                    continue
                assert state.get(name), (name, pos)
                for d in sorted(state[name]):
                    add(mode, "reaches", d, t["occurrence"], pos, name, "possible")
            for t in records_here:
                if t["kind"] not in ("init", "write"):
                    continue
                name = t["name"]
                vals = [t["occurrence"]]
                if name == HIGH and t["kind"] == "init":
                    vals = ["prior:"+HIGH] if mode == "bypass" else vals + ["prior:"+HIGH]
                if name == "lastGeneratedUID" and t["kind"] == "init":
                    vals.append("prior:"+name)
                definition(state, name, vals, not fast and pos == stores[1])
            if pos == first:
                for name in sorted(address):
                    definition(state, name, ["out:"+name], weak=True)
        assert state[HIGH] == ({"prior:"+HIGH} if mode == "bypass" else
                               {lookup(indexed[int(w["shift"])], kind="write", name=HIGH)["occurrence"]})
        assert len(state[ret["name"]]) == 1
    return evidence, edges


def all_children(node):
    todo = [node]
    while todo:
        n = todo.pop()
        yield n
        todo.extend(n.children)


def main(scratch, out):
    bindings = read(out / "bindings.csv")
    evidence, edges = [], []
    for witness in read(PATHS):
        row, flow = probe(witness, bindings, scratch)
        evidence.append(row)
        edges.extend(flow)
    assert len(evidence) == 4 and len(edges) == len({e["id"] for e in edges})
    save(out, "declarations", evidence)
    save(out, "flow", edges)


if __name__ == "__main__":
    assert __debug__
    main(*map(Path, sys.argv[1:]))
