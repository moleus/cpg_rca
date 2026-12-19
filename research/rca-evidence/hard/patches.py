"""Retrospective tags only. No raw lines leave the machine."""

from common_h import read, write, LAB, root, all_rows, TEMP
import subprocess, re, json
from collections import Counter, defaultdict

# Positive patterns on a single changed line. Labels are non-exclusive.
rules = {
    "null_guard": r"(?:[!=]=\s*null\b|\bnull\s*[!=]=|\b(?:requireNonNull|checkNotNull|nonNull|isNull)\s*\()",
    "lock_thread": r"\bsynchronized\b|\bvolatile\b|\.(?:lock|unlock|notifyAll|await|compareAndSet|interrupt|wait|notify|submit|shutdownNow)\s*\(|\b(?:Atomic\w+|Concurrent\w+|ReentrantLock|ThreadLocal)\b",
    "lifecycle": r"\.(?:close|closeQuietly|dispose|shutdown|release|stop|abort|rollback|cancel|destroy)\s*\(|\bfinally\s*\{|\btry\s*\(",
    "time_retry": r"\b(?:[a-zA-Z_$]*[Tt]imeout[a-zA-Z_$]*|[a-zA-Z_$]*[Rr]etr(?:y|ies)\w*|TimeUnit|[a-zA-Z_$]*[Bb]ackoff\w*)\b|\bThread\.sleep\b",
    "boundary": r"\b(?:size|length|isEmpty|hasNext|indexOf|substring|subList|limit|remaining)\s*\(|\blength\b\s*[<>=]|\bMath\.(?:min|max)\s*\(",
    "codec": r"\b(?:[\w$]*(?:[Ss]erializ|[Dd]ecod|[Ee]ncod|[Pp]ars(?:e|ing))\w*|Charset|UTF_8|ByteBuffer)\b|\.(?:getBytes|readInt|readLong|writeInt|writeLong|readUTF|writeUTF)\s*\(",
    "throw_catch": r"\b(?:catch\s*\(|throw\s+(?:new\s+)?\w+)",
    "configuration": r"\b(?:Configuration|Properties|[\w$]*[Cc]onfig(?:uration)?|[\w$]*[Pp]ropert(?:y|ies))\b|\.(?:getBoolean|getInt|getLong|getFloat|getString|setInt|setBoolean)\s*\(",
    "mutation": r"\.(?:set[A-Z]\w*|add|addAll|put|putIfAbsent|remove|removeAll|clear|reset|update|delete|append|offer)\s*\(|\bthis\.\w+\s*=[^=]",
    "branch": r"\b(?:if|switch|while|for)\s*\(|\belse\b|\?[^:]+:",
    "return": r"\breturn\b",
    "logging": r"(?i)\b\w*(?:log|logger)\w*\.(?:error|warn|info|trace|debug|fatal)\s*\(",
    "assignment": r"\b[\w$.]+\s*=(?!=)",
}
patterns = {k: re.compile(v) for k, v in rules.items()}


def tag(raw):
    changed = [
        x
        for x in raw.decode("utf-8", "replace").splitlines()
        if x[:1] in ("+", "-") and not x.startswith(("--- ", "+++ "))
    ]
    lines = [
        x
        for x in changed
        if x[1:].strip()
        and not x[1:].strip().startswith(("//", "/*", "*", "import ", "package "))
        and re.search(r"[a-zA-Z0-9_]", x)
    ]
    found = Counter()
    added = Counter()
    removed = Counter()
    for x in lines:
        for name, pattern in patterns.items():
            if pattern.search(x[1:]):
                found[name] += 1
                (added if x[0] == "+" else removed)[name] += 1
    main = "other" if lines else "no_signal"
    if lines and found["logging"] == len(lines):
        main = "logging_only"
    elif found:
        main = max(
            found,
            key=lambda k: (
                found[k]
                / (2 if k in ["branch", "return", "logging", "assignment"] else 1),
                -list(rules).index(k),
            ),
        )
    specific = [x for x in list(rules)[:9] if x in found]
    return dict(
        patch_kind=main,
        delta="|".join(k for k in rules if k in found),
        add_tags="|".join(k for k in rules if added[k]),
        remove_tags="|".join(k for k in rules if removed[k]),
        changed_lines=len(changed),
        code_lines=len(lines),
        marked_lines=max(found.values(), default=0),
        evidence="none"
        if not found
        else "multi"
        if len(specific) > 1
        else "single"
        if len(specific) == 1
        else "generic",
    )


def run():
    wanted = {r["issue"]: r for r in all_rows() if r.get("audited") == "1"}
    paths = defaultdict(list)
    for folder in ["apache", "apache/validation", "deep/fresh"]:
        for row in read(LAB / folder / "targets.csv"):
            if row["issue"] in wanted:
                paths[row["issue"]].append(row["path"])
    assert set(paths) == set(wanted) and len(paths) == 7861
    out = []
    with (TEMP / "deltas.jsonl").open("w") as f:
        for k, r in sorted(wanted.items()):
            assert len(paths[k]) == int(r["files"])
            raw = subprocess.check_output(
                [
                    "git",
                    "-C",
                    str(root(r["repo"]) / r["repo"]),
                    "--literal-pathspecs",
                    "diff",
                    "--no-ext-diff",
                    "--no-textconv",
                    "--no-renames",
                    "--unified=0",
                    r["parent"],
                    r["fix"],
                    "--",
                    *paths[k],
                ]
            )
            assert raw, k
            item = dict(issue=k, **tag(raw))
            out.append(item)
            print(json.dumps(item), file=f)
            if len(out) % 500 == 0:
                print(len(out), k, flush=True)
    write("patches.csv", out)


if __name__ == "__main__":
    run()
