"""Retrospective compatibility of production operations with reported failures."""

import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np


def pattern(s):
    return re.compile(s, re.ASCII | re.IGNORECASE)


RULES = {k: pattern(v) for k, v in json.loads(Path(__file__).with_suffix(".json").read_text()).items()}
TERMS = {
    "comparator": (
        r"\b(?:compare|compareTo)\s*\(",
        r"\b(?:int|Integer)\s+compare(?:To)?\s*\(",
        r"(?:\breturn\s+(?:\(\s*int\s*\)\s*)?\(?\s*[\w.()]+\s*-\s*\w|\?\s*-?1\s*:\s*-?1\b)",
    ),
    "uri": (
        r"(?:\b(?:URI|URL|File|Path|URLDecoder|URLEncoder)\b|encode|decode|escape|normalize)",
        r"\b(?:toURI|toURL|URI|URL|encode\w*|decode\w*|\w*escape\w*|normalize\w*|getPath|toPath)\s*\(",
        r"(?:\.(?:replace\w*|charAt|append|substring)\s*\(|\bnew\s+(?:URI|URL)\s*\(|%[a-f0-9]{2})",
    ),
    "arguments": (
        r"(?:command|argument|cmdline|classpath|(?:^|\W)args?\b)",
        r"(?:\b(?:add|set|create|parse)\w*(?:arg|option|line)|\.(?:add|append|split|trim|strip|replace\w*)\s*\()",
        r"""(?:\.(?:split|trim|strip|replace\w*)\s*\(|["']\s*(?:-{1,2}\w|\s+["'])|quote|space)""",
    ),
    "property": (
        r"(?:json|serializ|mapper|propert|field|annotation|\b(?:get|set|is)\w+\s*\()",
        r"(?:json|serializ|mapper|propert|field|annotation)",
        r"(?:\b(?:write\w*|read\w*|convertValue|configure|register\w*|setVisibility)\s*\(|@Json)",
    ),
    "numeric": (
        r"\b(?:int|long|double|float|decimal|numeric|BigDecimal|BigInteger|precision|scale|timestamp|number|integer)\b",
        r"(?:\b(?:DECIMAL|numeric|BigDecimal|BigInteger|precision|scale|timestamp)\b|\bparse\w*\s*\(|\.(?:\w*Value|setScale)\s*\()",
        r"(?:\(\s*(?:int|short|byte|float)\s*\)|\b(?:float|double|decimal|precision|scale|round\w*)\b|[*/%])",
    ),
    "buffer": (
        r"(?:\b(?:bytes?|stream)\b|buffer|allocat|\.read\w*\s*\(|\w+\s*\[\s*\w+\s*\])",
        r"(?:read(?:Fully)?\s*\(|\.(?:remaining|capacity|position|limit|hasRemaining|readableBytes)\s*\(|\bnew\s+byte\s*\[|allocat)",
        r"(?:\b(?:size|length|offset|position|remaining|limit|capacity|readableBytes|readFully)\b|(?:^|[;{}])\s*\w+\.read\s*\()",
    ),
    "type": (
        r"(?:\b(?:Object|instanceof|Class|Iterator|Serializable)\b|serializ|\(\s*[a-z_$][\w.$]*\s*\)\s*[a-z_$])",
        r"(?:\b(?:instanceof|cast|getClass|asSubclass|next)\b|serializ|\(\s*[a-z_$][\w.$]*\s*\)\s*[a-z_$])",
        r"(?:\b(?:Object|Class|Iterator|Map|List|Collection)\b|serializ|\.(?:get|next)\s*\()",
    ),
}
TESTS = {k: tuple(map(pattern, v)) for k, v in TERMS.items()}
FIELD = pattern(r"""\b(?:unrecognized field|unknown property)\s+["']?([a-z_$][\w$]*)""")
TYPES = re.compile(r"\b(?:[a-z_$][\w$]*\.)+([A-Z][\w$]*)\b", re.ASCII)


def query(observation):
    logs, headers, _ = observation
    text = "\n".join([*logs, *headers])
    keys = tuple(sorted(k for k, term in RULES.items() if term.search(text)))
    fields = {m.lower() for m in FIELD.findall(text)} if "property" in keys else set()
    types = {m for line in [*logs, *headers] if "type" in keys and RULES["type"].search(line)
             for m in TYPES.findall(line) if not m.endswith(("Error", "Exception"))}
    return keys, fields, types


def strength(evidence, body):
    keys, fields, types = evidence
    value = 0
    for name in keys:
        first, second, third = TESTS[name]
        basic = bool(first.search(body))
        middle = basic and bool(second.search(body))
        level = int(basic) + int(middle) + int(middle and bool(third.search(body)))
        if name == "property" and fields:
            names = {t.lower() for t in re.findall(r"[\w$]+", body, re.ASCII)}
            if any(prefix + f in names for prefix in ("", "get", "set", "is") for f in fields):
                level = max(level, 3 + int(basic))
        if name == "type" and types and basic:
            shared = types.intersection(re.findall(r"[\w$]+", body, re.ASCII))
            level = min(4, level + len(shared))
        value = max(value, level)
    return value


def evidence_vector(rows, direct, files, evidence):
    marks = np.zeros(len(rows), dtype=np.int8)
    strata = defaultdict(list)
    spans = defaultdict(list)
    if not 0 <= direct <= len(rows):
        raise ValueError("declaration count")
    for i, row in enumerate(rows):
        if len(row) != 25 or row[0] or row[3] not in ("0", "1") or row[15] not in ("0", "1", "2", "3"):
            raise ValueError("anonymous inventory")
        if i >= direct:
            if not row[1].startswith("u"):
                raise ValueError("unmatched row")
            continue
        if row[1] != str(i + 1):
            raise ValueError("ID alignment")
        if not evidence[0] or row[3] == "0":
            continue
        path, tail = row[2].rsplit(":", 1)
        lo, hi = map(int, tail.split(" ", 1)[0].split("-"))
        spans[path].append((i, lo, hi))
    invalid = 0
    for path, group in spans.items():
        lines = re.split(r"\r\n?|\n", files[path].decode("utf-8", "replace"))
        for i, lo, hi in group:
            if not 0 < lo <= hi <= len(lines):
                invalid += 1
                continue
            strata[rows[i][15]].append(i)
            marks[i] = strength(evidence, "\n".join(lines[lo-1:hi]))
    shifted = np.zeros_like(marks)
    for indices in strata.values():
        idx = sorted(indices)
        shifted[idx] = np.roll(marks[idx], len(idx) // 2)
    return marks, shifted, invalid, sum(map(len, strata.values()))


def scores(base, marks, shifted):
    n = len(base)
    if not n or base.shape != (n,) or not (base.shape == marks.shape == shifted.shape):
        raise ValueError("rank dimension")
    if np.any((base < 1) | (base > n)) or np.any((marks < 0) | (marks > 4)):
        raise ValueError("bounds")
    if not np.array_equal(np.sort(marks), np.sort(shifted)):
        raise ValueError("control")
    offset = base.astype(np.int64)
    factor = np.array([1, 2, 4, 8, 16], dtype=np.int64)
    out = {}
    for name, vector in (("contract", marks), ("rotated", shifted)):
        out[name] = -(offset + 5) * factor[4 - vector]
    out["priority"] = marks.astype(np.int64) * (n + 1) - offset
    return out
