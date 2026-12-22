"""Assign an old line or insertion gap to the innermost touched declarations."""

import re


def split_labels(spans, hunks):
    touched = set()
    contacts = []
    for first, count in hunks:
        if first < 0 or count < 0 or (count and first == 0):
            raise ValueError((first, count))
        for key, (lo, hi) in spans.items():
            if count:
                start, stop = max(first, lo), min(first + count, hi + 1)
            elif lo <= first < hi:
                start, stop = first, first + 1
            else:
                continue
            if start < stop:
                touched.add(key)
                contacts.append((key, start, stop, not count))
    owners = set()
    ranges = sorted({spans[other] for other in touched})
    for key, start, stop, gap in contacts:
        lo, hi = spans[key]
        frontier = start
        for left, right in ranges:
            if left > frontier:
                break
            if lo <= left and right <= hi and (left, right) != (lo, hi):
                frontier = max(frontier, right + 1 - gap)
        if frontier < stop:
            owners.add(key)
    return owners, touched - owners


def file_labels(wave, spans, patch):
    hunks = [(int(a), int(n or 1)) for a, n in re.findall(r"^@@ -(\d+)(?:,(\d+))? ", patch, re.MULTILINE)]
    owners, enclosing = split_labels(spans, hunks)
    return (owners if wave == "twentieth" else owners | enclosing), enclosing
