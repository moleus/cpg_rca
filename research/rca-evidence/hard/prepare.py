"""Validate the public descriptions; derive input attributes without Jira title or patch text."""

from common_h import TEMP, TMP, batches, all_rows, indexed, write
from inventory import source, signals, build, THROW, TEXT, CAUSE
import json, re, subprocess, hashlib, time, urllib.parse
from collections import Counter

F = re.compile(r"\bat ([\w.$]+)\.([\w$]+)\(([^()/:]+\.java):(\d+)\)")
RULES = [
    (
        "memory",
        r"outofmemory|heap space|GC overhead|stackoverflow|direct buffer memory",
    ),
    (
        "concurrency",
        r"concurrentmodification|deadlock|interruptedexception|rejectedexecution|illegalmonitorstate|race condition|lock acquisition",
    ),
    ("timeout", r"time[d ]*out|deadline exceeded|lease expired"),
    ("null", r"nullpointerexception|must not be null|cannot invoke .{1,100} is null"),
    (
        "bounds",
        r"indexoutofbounds|negativearraysize|bufferunderflow|bufferoverflow|nosuchelementexception|arithmeticexception",
    ),
    (
        "type_link",
        r"classcast|classnotfound|noclassdeffound|nosuchmethod|illegalaccess|linkageerror|instantiationexception|unsupportedclassversion|serviceloader",
    ),
    (
        "parse",
        r"par(?:se|sing|ser)exception|invalidprotocol|deserial|serializ|malformed|json(mapping|parse)|numberformat|syntax error|cannot parse|invalid format|invalid utf|encoding|decod",
    ),
    (
        "auth",
        r"accesscontrol|accessdenied|permission denied|unauthorized|authentication|failed to login|kerberos|sasl|certificateexception|sslhandshake",
    ),
    (
        "network",
        r"unknownhost|connection (?:refused|reset|closed)|connectexception|socketexception|broken pipe|closedchannel|unresolvedaddress|noroutetohost|bindexception",
    ),
    (
        "storage",
        r"filenotfound|nosuchfile|no space left|checksum|corrupt|diskerror|eofexception|alreadyexists|not a directory|pathnotfound|file does not exist",
    ),
    (
        "argument",
        r"illegalargument|invalidargument|validationexception|unsupportedoperation|invalidconfig|configurationexception",
    ),
    (
        "state",
        r"illegalstate|assertionerror|assertionfailed|failed assertion|invariant|precondition|unexpected state",
    ),
    ("io", r"ioexception|read failed|error writing"),
    (
        "build",
        r"compilation error|cannot find symbol|build failure|maven|tests run:|surefire|failed to execute goal",
    ),
]
compiled = [(tag, re.compile(p, re.I)) for tag, p in RULES]


def attributes(k, desc, repo):
    inv, q = signals(desc)
    log = q["selected"]
    diag = q["diagnostic"]
    lines = "\n".join(diag)
    frames = F.findall(desc)
    causes = [m.group() for m in CAUSE.finditer(lines)]
    labels = [name for name, rx in compiled if rx.search(lines)]
    primary = next(
        (name for name, rx in compiled if causes and rx.search(causes[-1])), None
    )
    primary = primary or next(
        iter(labels), "exception" if THROW.search(lines) else "message"
    )
    levels = Counter(build.LEVEL.search(x[:180])[0] for x in log)
    group = (
        "frames_only"
        if not log
        else "frames"
        if inv["frames"]
        else "exception"
        if inv["throw_lines"]
        else "log"
    )

    def has(pattern):
        return int(any(re.search(pattern, s) for s in log))

    row = dict(
        issue=k,
        repo=repo,
        signal=group,
        symptom=primary,
        symptoms="|".join(labels),
        **inv,
        error=levels["ERROR"] + levels["FATAL"],
        warn=levels["WARN"] + levels["WARNING"],
        thread_hint=has(r"\[[^]]{1,90}(?:[tT]hread|[pP]ool|[eE]xec|[wW]orker)[^]]*\]"),
        request_hint=has(
            r"(?i)\b(?:request|trace|span|correlation)[._ -]?id\s*[=:]\s*[\w-]{4,}"
        ),
        code_location=has(r"\w+\.java:\d+"),
        parsed_frames=len(frames),
    )

    # Token arrays and stack references in the local cache only.
    def terms(xs):
        return " ".join(TEXT.findall(" ".join(xs)))

    data = dict(
        terms=[
            terms(xs)
            for xs in (
                log,
                diag,
                q["plus_throw"],
                q["frame_only"],
                [
                    x
                    for x in q["plus_throw"]
                    if THROW.search(x) or re.search(r"\b(ERROR|FATAL)\b", x)
                ],
            )
        ],
        frames=[[file, method, int(line)] for owner, method, file, line in frames],
        named=list(
            dict.fromkeys(re.findall(r"\b[a-zA-Z_$][\w$]*[A-Z][\w$]*\b", lines))
        ),
    )
    return row, data


def extension(rows):
    for i in range(0, len(rows), 50):
        batch = rows[i : i + 50]
        keys = ",".join(batch)
        p = TEMP / (hashlib.sha256(keys.encode()).hexdigest() + ".json")
        if not p.exists():
            query = urllib.parse.urlencode(
                dict(
                    jql="key in (" + keys + ")",
                    maxResults=100,
                    fields="summary,description,created,resolutiondate",
                )
            )
            b = subprocess.check_output(
                [
                    "curl",
                    "-fsSL",
                    "--retry",
                    "3",
                    "--max-time",
                    "60",
                    "https://issues.apache.org/jira/rest/api/2/search?" + query,
                ]
            )
            assert "issues" in json.loads(b)
            p.write_bytes(b)
            time.sleep(0.35)
        for obj in json.loads(p.read_bytes())["issues"]:
            yield obj["key"], obj["fields"]


def run():
    cat = indexed(all_rows())
    sample = batches()
    out = {}
    internal = {}

    def add(k, desc):
        r = cat[k]
        row, d = attributes(k, desc, r["repo"])
        assert int(r.get("logs", r.get("log_lines"))) == row["events"], k
        out[k] = row
        if k in sample:
            internal[k] = d

    for issue, link, desc in source(TMP):
        k = issue["issue"]
        if k in cat:
            add(k, desc)
    assert len(out) == 7861 and set(internal) == set(sample)
    (TEMP / "input.json").write_text(json.dumps(internal))
    print("Local", len(out), len(internal), flush=True)
    for k, obj in extension(sorted(set(cat) - set(out))):
        if build.digest(obj) == cat[k]["fields_sha256"]:
            add(k, obj["description"] or "")
        else:
            print("drift", k, flush=True)
    print("total", len(out), "missing", list(set(cat) - set(out))[:20])
    write("signals.csv", [out[k] for k in sorted(out)])


if __name__ == "__main__":
    run()
