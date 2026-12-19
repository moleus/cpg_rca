"""Generate paired observations from the exact same issues. No target paths."""

import json
import re
from collections import Counter
from dataclasses import dataclass

from inputs import TMP, build, cases, tree, write

WEIGHT = {
    "FATAL": 6,
    "ERROR": 5,
    "WARN": 4,
    "WARNING": 4,
    "INFO": 3,
    "DEBUG": 2,
    "TRACE": 1,
}
JFILE = re.compile(r"(?<![A-Za-z0-9_$])([A-Z][\w$]*)\.java:(?:([\w$]+)\()?(\d+)\)?")
QUALIFIED = re.compile(r"(?:[a-z_][\w$]*[.])+([A-Z][\w$]*)(?=\s*[(:\-\[]|\s{2,})")
JAVA_SHAPE = re.compile(
    r"(?:\b[a-z_][\w$]*\.){2,}[\w$]+|\b[A-Z][a-z]+[A-Z][a-zA-Z0-9_$]*\b"
)


@dataclass
class Event:
    level: str
    cls: str
    line: int
    prefix: str
    body: str


def parse(s):
    m = build.LEVEL.search(s[:180])
    assert m
    level = m.group()
    tail = s[m.end() :]
    cls = ""
    line = 0
    end = m.end()
    # Do not interpret exception cause names as logger names. Require early prefix.
    position = JFILE.search(tail[:210])
    fq = QUALIFIED.search(tail[:210])
    if position and (
        " at " not in tail[: position.start()]
        and not tail[: position.start()].strip().startswith(":")
    ):
        cls = position[1].split("$")[0]
        line = int(position[3])
        end += position.end()
    elif (
        fq
        and not fq[1].endswith(("Exception", "Error"))
        and not tail[: fq.start()].strip().startswith(":")
    ):
        cls = fq[1].split("$")[0]
        end += fq.end()
        p = re.match(r"\s*\([^)]{1,100}\)", s[end:])
        if p:
            end += p.end()
    else:
        prefix = re.match(
            r"\]?\s*(?:\[[^\]]{0,180}\]\s*)?(?:[\d,.:T-]*\d\d:\d\d:\d\d[.,]?\d*\s*)?",
            tail,
        )
        end += prefix.end()
    body = s[end:].lstrip(" ):-\t]")
    prefix = s[: len(s) - len(body)]
    return Event(level, cls, line, prefix, body)


def mask(s, classes):
    s = JAVA_SHAPE.sub(" ", s)
    return re.sub(
        r"[a-zA-Z][\w$]*", lambda m: " " if m.group() in classes else m.group(), s
    )


def severe(events):
    return max(range(len(events)), key=lambda i: (WEIGHT[events[i].level], i))


def variants(lines, classes, versions):
    events = [parse(s) for s in lines]
    choice = severe(events)
    opened, before = versions if versions is not None else ([], [])
    return dict(
        full=lines,
        body=[e.body for e in events],
        header=[e.prefix for e in events],
        cls=[e.cls for e in events],
        masked=[mask(e.body, classes) for e in events],
        first=lines[:1],
        last=lines[-1:],
        severe=[lines[choice]],
        single_body=[events[choice].body],
        error_only=[s for s, e in zip(lines, events) if WEIGHT[e.level] >= 5],
        timed=[s for s in lines if build.CLOCK.search(s[:180])],
        opened=opened,
        before=before,
        without_build=[
            s for s in lines if not re.match(r"^\s*\[(?:ERROR|WARNING|INFO)\]", s)
        ],
    )


def make():
    logs = json.loads((TMP / "logs.json").read_text())
    versions = json.loads((TMP / "rewound.json").read_text())
    details = []
    with (TMP / "views.tsv").open("w") as stream:
        for i, c in enumerate(cases()):
            k = c["key"]
            paths = tree(c)
            names = {p.rsplit("/", 1)[-1][:-5] for p in paths}
            ls = logs[k]
            es = [parse(s) for s in ls]
            modes = variants(ls, names, versions.get(k))
            if i == 0:
                print("issue", *modes, sep="\t", file=stream)
            print(
                k,
                *(
                    " ".join(re.findall("[a-zA-Z]{2,80}", " ".join(v)))
                    for v in modes.values()
                ),
                sep="\t",
                file=stream,
            )
            details.append(
                dict(
                    issue=k,
                    repo=c["repo"],
                    split=c["split"],
                    events=len(ls),
                    unique=len(set(ls)),
                    java_header=sum(bool(e.cls) for e in es),
                    known_header=sum(e.cls in names for e in es),
                    with_line=sum(bool(e.line) for e in es),
                    timed=len(modes["timed"]),
                    severe=len(modes["error_only"]),
                    build_like=len(ls) - len(modes["without_build"]),
                )
            )
    write("event_counts.csv", details)
    print(Counter(r["repo"] for r in details if r["known_header"]))


if __name__ == "__main__":
    make()
