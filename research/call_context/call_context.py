"""Explore saved synchronous FLOW control paths with an explicit return address."""

import re
from collections import Counter, defaultdict, deque

UNCERTAIN_CODE = re.compile(r"\b(?:go|defer|await|async)\s|&&|\|\||\?")


def unresolved(unit, markers, graphs):
    targets = unit["internal_callee_full_names"]
    if len(markers) > 1:
        return "multiple_log_markers"
    if targets:
        if len(targets) != 1 or len(unit["call_node_ids"]) != len(unit["callee_full_names"]):
            return "lost_call_mapping"
        if markers or UNCERTAIN_CODE.search(unit["code"]):
            return "compound_or_async"
        if targets[0] not in graphs:
            return "missing_callee"
    return None


def explore(flow, catalog, query=None, max_states=10000, max_depth=8):
    """Match the entire catalog-log sequence through a normal root return.

    With query=None, survey reachable physical log IDs without enumerating paths.
    Branch predicates are not solved. Unresolved live paths stop with a reason.
    """
    graphs = {}
    for method, graph in flow["methods"].items():
        edges = defaultdict(list)
        for edge in graph["edges"]:
            edges[edge["source_id"]].append(edge["target_id"])
        graphs[method] = (graph, {n["node_id"]: n for n in graph["nodes"]}, edges)
    root = flow["entrypoint_full_name"]
    if root not in graphs:
        return "unknown", set(), {"missing_root": 1}, 0
    start = graphs[root][0]["start_node_id"]
    queue = deque([(root, start, (), 0)])
    seen = set()
    observed = set()
    issues = Counter()
    complete = False
    while queue:
        state = queue.popleft()
        if state in seen:
            continue
        if len(seen) >= max_states:
            issues["state_budget"] += 1
            break
        seen.add(state)
        method, node, stack, i = state
        graph, nodes, edges = graphs[method]
        unit = nodes.get(node)
        successors = edges.get(node, ())
        if unit is None and node != graph["start_node_id"] and node not in graph["return_node_ids"]:
            issues["missing_node"] += 1
            continue
        targets = ()
        if unit:
            markers = [key for key in unit["call_node_ids"] if key in catalog]
            issue = unresolved(unit, markers, graphs)
            if issue:
                issues[issue] += 1
                continue
            if markers:
                marker = markers[0]
                observed.add((method, marker))
                if query is not None:
                    if i >= len(query) or marker != query[i]:
                        continue
                    i += 1
            targets = unit["internal_callee_full_names"]
        if targets:
            child = targets[0]
            if method == child or any(frame[0] == child for frame in stack):
                issues["recursive_call"] += 1
            elif len(stack) >= max_depth:
                issues["depth_budget"] += 1
            elif not successors or node in graph["return_node_ids"] or unit["kind"] == "return":
                issues["missing_continuation"] += 1
            else:
                for successor in successors:
                    frames = stack + ((method, successor),)
                    queue.append((child, graphs[child][0]["start_node_id"], frames, i))
        elif node in graph["return_node_ids"] or (unit and unit["kind"] == "return"):
            if stack:
                caller, continuation = stack[-1]
                queue.append((caller, continuation, stack[:-1], i))
            elif query is None or i == len(query):
                complete = True
                if query is not None:
                    break
        elif successors:
            queue.extend((method, next_node, stack, i) for next_node in successors)
        else:
            issues["unclassified_exit"] += 1
    if flow.get("max_depth_reached"):
        issues["upstream_depth_limit"] += 1
    if flow.get("cycle_warnings"):
        issues["upstream_cycle_warning"] += 1
    verdict = "possible" if complete else ("unknown" if issues else "impossible")
    return verdict, observed, dict(issues), len(seen)
