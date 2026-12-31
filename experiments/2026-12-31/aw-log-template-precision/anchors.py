"""Diagnostic upper bound on negatives passing the literal checks alone."""
from functools import lru_cache


def passes(parts, message):
    # Pure literal comparison with only the minimum one character per slot.
    # This never supplies a CALL to the store.
    if not parts or not all(parts[:-1:2]) or len(parts) > 7:
        return False
    literals = parts[::2]
    if not any(c.isalpha() for c in literals[0]) or sum(c.isalnum() for s in literals for c in s)<4:
        return False

    @lru_cache(maxsize=None)
    def visit(i, pos):
        lit = literals[i]
        if not message.startswith(lit, pos):
            return False
        end = pos + len(lit)
        if i+1 == len(literals):
            return end == len(message)
        return any(visit(i+1, j) for j in range(end+1, len(message)+1))

    return visit(0, 0)
