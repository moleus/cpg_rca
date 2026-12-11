"""Ground truth from the gold patch (used only at scoring time)."""
import re

from .parse import is_candidate

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def parse_patch(patch):
    """Return {old_path: {'removed': set(old line numbers), 'adds': [(prev_old, next_old)]}} for existing files."""
    files = {}
    cur = None
    old = 0
    in_hunk = False
    block_removed = False
    block_added = False
    block_prev = None

    def close_block(next_old):
        nonlocal block_removed, block_added, block_prev
        if cur is not None and block_added and not block_removed:
            files[cur]["adds"].append((block_prev, next_old))
        block_removed = block_added = False

    for line in patch.split("\n"):
        if line.startswith("diff --git"):
            if in_hunk:
                close_block(old)
            in_hunk = False
            cur = None
            continue
        if not in_hunk and line.startswith("--- "):
            p = line[4:].strip()
            if p.startswith("a/"):
                cur = p[2:]
                files.setdefault(cur, {"removed": set(), "adds": []})
            else:
                cur = None
            continue
        m = HUNK.match(line)
        if m:
            if in_hunk:
                close_block(old)
            old = int(m.group(1))
            in_hunk = True
            block_prev = old - 1
            continue
        if not in_hunk or cur is None:
            continue
        if line.startswith("+++ "):
            continue
        if line.startswith("-"):
            files[cur]["removed"].add(old)
            block_removed = True
            old += 1
        elif line.startswith("+"):
            if not block_added:
                block_prev = old - 1
            block_added = True
        elif line.startswith("\\"):
            continue
        else:
            close_block(old)
            old += 1
            block_prev = old - 1
    if in_hunk:
        close_block(old)
    return {p: v for p, v in files.items() if is_candidate(p)}


def innermost_def(nodes, line_lo, line_hi=None):
    """Index of the innermost function node containing line_lo (and line_hi if given)."""
    best = -1
    best_span = None
    hi = line_lo if line_hi is None else line_hi
    for li, n in enumerate(nodes):
        if n["k"] != "f":
            continue
        if n["start"] <= min(line_lo, hi) and max(line_lo, hi) <= n["end"]:
            span = n["end"] - n["start"]
            if best_span is None or span <= best_span:
                best, best_span = li, span
    return best


def gold_functions(nodes, hunks):
    """Local indices of function nodes touched by the hunks of one file at base_commit."""
    out = set()
    for ln in hunks["removed"]:
        li = innermost_def(nodes, ln)
        if li >= 0:
            out.add(li)
    for prev, nxt in hunks["adds"]:
        li = innermost_def(nodes, prev, nxt)
        if li >= 0:
            out.add(li)
    return out
