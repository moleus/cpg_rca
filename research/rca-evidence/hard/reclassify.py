"""Refine symptom evidence separately so v1 and its fitted model stay reproducible."""

from common_h import TMP, read, indexed, all_rows, write
from prepare import compiled, source, extension, build, signals, THROW
import re
from collections import Counter

CAUSE_NAME = re.compile(r"\bCaused by:[ \t]*([\w.$]+)")
CATCH = re.compile(r"\bcatch\s*\(")


def choose(lines, prefer_cause):
    text = "\n".join(lines)
    matches = [k for k, rx in compiled if rx.search(text)]
    explicit = CAUSE_NAME.findall(text)
    q = next((k for k, rx in compiled if explicit and rx.search(explicit[-1])), "")
    generic = "exception" if THROW.search(text) else "message"
    name = (q if prefer_cause else "") or next(iter(matches), generic)
    return name, q, matches


def run():
    old = indexed(read("signals.csv"))
    cat = indexed(all_rows())
    rows = {}

    def add(k, desc):
        _, data = signals(desc)
        original, _, _ = choose(data["diagnostic"], False)
        assert original == old[k]["symptom"]
        improved, _, _ = choose(data["diagnostic"], True)
        nonframes = [
            s
            for s in desc.splitlines()
            if not build.FRAME.search(s)
            and (
                s[:2000] in data["selected"]
                or THROW.search(s)
                or CAUSE_NAME.search(s)
                or re.search(r"Suppressed:\s*\S", s)
            )
        ]
        visible, _, _ = choose(data["plus_throw"], False)
        # Exclude snippets of catch clauses and use the explicit exception before keyword matches.
        retained = [s for s in nonframes if not CATCH.search(s)]
        tag, cause, tags = choose(retained, True)
        if not retained:
            tag = "no_header"
        rows[k] = dict(
            issue=k,
            v1=original,
            with_cause=improved,
            no_frames=visible,
            symptom_v2=tag,
            explicit_cause=cause,
            label_source="cause" if cause else "keyword" if tags else "fallback",
            changed=int(original != tag),
            catch_lines=len(nonframes) - len(retained),
            match_count=len(tags),
        )

    for issue, link, desc in source(TMP):
        k = issue["issue"]
        if k in cat:
            add(k, desc)
    assert len(rows) == 7861
    for k, obj in extension(sorted(set(cat) - set(rows))):
        assert build.digest(obj) == cat[k]["fields_sha256"]
        add(k, obj["description"] or "")
    assert set(rows) == set(old)
    write("labels_v2.csv", [rows[k] for k in sorted(rows)])
    print(
        len(rows),
        Counter(r["label_source"] for r in rows.values()),
        sum(r["changed"] for r in rows.values()),
    )


if __name__ == "__main__":
    run()
