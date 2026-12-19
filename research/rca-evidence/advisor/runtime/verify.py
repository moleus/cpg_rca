"""Public numerical checks. Optional verification of cue counts from local description pages."""

import argparse
import csv
import gzip
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

from run import HERE, SOURCES, check, sha

LAB = Path(os.environ.get("RCA_EVIDENCE", HERE.parents[1]))
HARD = LAB / "hard"
H, C, O, N = "HBASE-13329", "CASSANDRA-2165", "HDDS-8920", "NIFI-9727"
TOKENS = {
    H: "HFileWriterImpl getMinimumMidpointArray getMidpoint ArrayIndexOutOfBoundsException diffIdx 32767 32768 overflow",
    C: "ByteBufferUtil inputStream DataInputStream EOFException hasRemaining available 0xff 255",
    O: "HddsClientUtils isSupportedCharacter doCharacterChecks verifyResourceName isLowerCase isDigit isStrictS3 unicode",
    N: "CorrelationAttributePartitioner findIndex getPartition ArrayIndexOutOfBoundsException nextInt hash partitions",
}
TARGET = {
    H: "getMinimumMidpointArray",
    C: "read",
    O: "isSupportedCharacter",
    N: "findIndex",
}
MODES = ["parent", "observe", "intervene", "fix_observe", "fix"]


def rows(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt") as stream:
        yield from csv.DictReader(stream)


def table(name):
    return list(rows(HERE / (name + ".csv")))


def compare(name, expected, save):
    expected = list(expected)
    if save:
        with (HERE / (name + ".csv")).open("w") as stream:
            writer = csv.DictWriter(stream, fieldnames=expected[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(expected)
    check(
        table(name) == [{k: str(v) for k, v in row.items()} for row in expected], name
    )


def subjects(catalog):
    sources = table("sources")
    check(sha((HERE / "sources.csv").read_bytes()) == SOURCES, "source pin")
    with gzip.open(HARD / "targets.jsonl.gz", "rt") as stream:
        targets = {
            r["issue"]: r["methods"]
            for r in map(json.loads, stream)
            if r["issue"] in TARGET
        }
    for k, method in TARGET.items():
        case = catalog[k]
        check(
            case["cohort"] == "hard"
            and case["hard_clean"] == "1"
            and case["split"] in ("test", "fresh"),
            k,
        )
        check(case["code_connected"] == "0", k)
        files = [s for s in sources if s["issue"] == k]
        for file in files:
            check(
                file["sha"] == case[file["revision"]] and file["repo"] == case["repo"],
                k + " revision",
            )
        [(path, offset, first, last, _, _)] = [
            r for r in targets[k] if r[4] == method and r[5]
        ]
        check(
            any(
                s["path"] == path
                and s["revision"] == "parent"
                and int(s["first"]) <= first
                and int(s["last"]) >= last
                for s in files
            ),
            k + " target",
        )
        fields = [
            "issue",
            "repo",
            "split",
            "cohort",
            "hard_clean",
            "strict_clean",
            "events",
            "frames",
            "sites",
            "code_connected",
            "full",
            "parent",
            "fix",
        ]
        yield {
            **{field: case[field] for field in fields},
            "file": path,
            "method": method,
            "first": first,
            "last": last,
            "byte": offset,
            "link": f"https://github.com/apache/{case['repo']}/blob/{case['parent']}/{path}#L{first}-L{last}",
        }


def cues(root, catalog):
    sys.path.insert(0, str(LAB / "quality/jira"))
    from inventory import build, signals

    for k, names in TOKENS.items():
        case = catalog[k]
        folder = "fresh" if case["split"] == "fresh" else "validation"
        files = sorted((root / folder / "jira" / k.split("-")[0]).glob("*.json"))
        matches = [
            i["fields"]
            for f in files
            for i in json.loads(f.read_bytes())["issues"]
            if i["key"] == k
        ]
        check(
            len(matches) == 1 and build.digest(matches[0]) == case["fields_sha256"],
            k + " Jira snapshot",
        )
        _, q = signals(matches[0]["description"] or "")
        check(len(q["selected"]) == int(case["events"]), k + " events")
        tests = {
            t: re.compile(
                r"(?<![A-Za-z0-9_$])" + re.escape(t) + r"(?![A-Za-z0-9_$])",
                re.IGNORECASE | re.ASCII,
            )
            for t in names.split()
        }
        tests["negative_number"] = re.compile(r"(?<![0-9])-[0-9]{3,}(?![0-9])")
        tests["non_ascii_alnum"] = None
        for term, expr in tests.items():
            row = {"issue": k, "cue": term}
            for view in ("selected", "diagnostic", "description"):
                row[view] = sum(
                    bool(expr.search(line))
                    if expr
                    else any(ord(c) > 127 and c.isalnum() for c in line)
                    for line in q[view]
                )
            yield row


def validate_cues():
    data = {(r["issue"], r["cue"]): r for r in table("hints")}
    check(
        len(data) == sum(len(terms.split()) + 2 for terms in TOKENS.values()),
        "hint count",
    )
    for k, names in TOKENS.items():
        for name in names.split() + ["non_ascii_alnum", "negative_number"]:
            row = data[k, name]
            check(
                int(row["diagnostic"]) >= int(row["selected"]) >= 0
                and int(row["description"]) in (0, 1),
                k + " hint",
            )
    check(
        int(data[O, "non_ascii_alnum"]["selected"])
        and data[O, "isSupportedCharacter"]["description"] == "1",
        "Ozone cue",
    )
    check(
        int(data[H, "getMinimumMidpointArray"]["diagnostic"])
        and int(data[N, "getPartition"]["diagnostic"]),
        "diagnostic clues",
    )
    for k, term in (
        (H, "diffIdx"),
        (O, "isLowerCase"),
        (C, "hasRemaining"),
        (N, "nextInt"),
    ):
        check(data[k, term]["diagnostic"] == "0", k + " observation token")


def check_matrix():
    totals = {}
    for k, n in ((H, 90), (C, 514), (O, 131072), (N, 196612)):
        part = [
            {key: int(value) for key, value in r.items() if key not in ("issue", "bin")}
            for r in table("matrix")
            if r["issue"] == k
        ]
        a = part[0]
        check(
            a["n"] == n
            and all(v == sum(b[field] for b in part[1:]) for field, v in a.items()),
            k + " grid coverage",
        )
        check(
            0 < a["fail_before"] < n
            and a["fail_after"]
            == a["fail_intervention"]
            == a["regressed"]
            == a["signal_after"]
            == 0,
            k + " after",
        )
        check(
            a["recovered"]
            == a["intervention_recovered"]
            == a["signal"]
            == a["signal_in_fail"]
            == a["fail_before"],
            k + " recovered",
        )
        check(a["intervention_same_controls"] == n - a["fail_before"], k + " controls")
        totals[k] = a
    for k, r in totals.items():
        lines = [x for x in table("lines") if x["issue"] == k]
        check(
            lines
            and all(
                int(x["fail_total"]) == r["fail_before"]
                and int(x["pass_total"]) == r["n"] - r["fail_before"]
                and 0 <= int(x["pass_executed"]) <= int(x["pass_total"])
                and 0 <= int(x["fail_executed"]) <= int(x["fail_total"])
                for x in lines
            ),
            k + " line counts",
        )
        probes = [
            x
            for x in table("probes")
            if x["method"] == TARGET[k]
            and x["revision"] == "parent"
            and x["probe"] != "enter"
        ]
        executed = {int(x["line"]) for x in lines}
        missed = {int(p["line"]) for p in probes} - executed
        # The old NiFi while condition is impossible for a positive queue count.
        check(
            probes and missed == ({75} if k == N else set()), k + " unexecuted probes"
        )
        check(max(executed) - min(executed) < 64, k + " line encoding")
        views = {x["view"]: x for x in table("ambiguity") if x["issue"] == k}
        check(len(views) == 7, k + " views")
        for x in views.values():
            pairs, collisions = int(x["total_pairs"]), int(x["same_pairs"])
            check(
                pairs == r["fail_before"] * (r["n"] - r["fail_before"])
                and 0 <= collisions <= pairs,
                k + " pairs",
            )
            check(
                int(x["mixed"])
                <= int(x["min_errors"])
                <= min(int(x["failed"]), int(x["passed"])),
                k + " mixed cells",
            )
        for order in [
            ("lines", "lines_visits"),
            (
                "output",
                "output_lines",
                "output_lines_visits",
                "output_lines_visits_path",
            ),
            ("output", "output_context"),
        ]:
            counts = [int(views[label]["same_pairs"]) for label in order]
            check(sorted(counts, reverse=True) == counts, k + " partitions")
        check(int(views["output_context"]["same_pairs"]) == 0, k + " context")


def observations(name, count):
    runs = defaultdict(dict)
    for r in table(name):
        key = (r["issue"], r["example"])
        check(r["mode"] not in runs[key], name + " duplicate")
        runs[key][r["mode"]] = r
    check(len(runs) == count, name + " cases")
    for (k, _), group in runs.items():
        check(list(group) == MODES, k + " modes")
        for raw, watch in [("parent", "observe"), ("fix", "fix_observe")]:
            fields = ["fault_line"] + (
                ["result"]
                if name == "consumers"
                else ["outcome", "value", "ok", "available"]
            )
            check(
                all(group[raw][f] == group[watch][f] for f in fields),
                k + " observer side effects",
            )
            check(
                group[raw]["event_line"] == "0" and group[watch]["changed"] == "0",
                k + " switches",
            )
        check(
            bool(int(group["observe"]["signal"]))
            == bool(int(group["intervene"]["changed"])),
            k + " intervention",
        )
    return runs


def preflight():
    examples = observations("examples", 19)
    consumers = observations("consumers", 11)
    for row in table("pairs"):
        k = row["issue"]
        a, b = (examples[k, row[field]]["observe"] for field in ("left", "right"))
        check(
            a["value"] == b["value"]
            and int(row["same_boundary"]) == 1
            and a["signal"] != b["signal"],
            k + " matched outcomes",
        )
        if row["boundary"] != "raw_index":
            check(
                a["outcome"] == b["outcome"] and a["fault_line"] == b["fault_line"],
                k + " failure site",
            )
        check(
            int(row["same_lines"]) == (a["lines"] == b["lines"])
            and int(row["same_visit_count"]) == (a["visits"] == b["visits"]),
            k + " coverage",
        )
    for n in (1, 128):
        for mode in ("observe", "intervene", "fix_observe"):
            row = consumers[C, "deserialize_" + str(n)][mode]
            check(
                int(row["result"]) == n
                and int(row["bulk_calls"]) == n + 2
                and int(row["bulk_bytes"]) == 8 * n + 8
                and row["updates"] == "0",
                "bulk route",
            )
    check(
        consumers[C, "unsigned_byte"]["observe"]["result"] == "EOFException"
        and consumers[C, "unsigned_byte"]["fix"]["result"] == "255",
        "byte path",
    )
    check(
        consumers[O, "also_dots"]["observe"]["result"]
        == consumers[O, "also_dots"]["fix"]["result"]
        == "IllegalArgumentException",
        "secondary cause",
    )
    check(
        examples[H, "invalid_length"]["fix"]["ok"] == "0"
        and examples[H, "overflow"]["fix"]["ok"] == "1",
        "counterexample",
    )
    check(
        consumers[N, "missing"]["observe"]["fault_line"] == "53"
        and consumers[N, "missing"]["observe"]["event_line"] == "77",
        "NiFi path",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--save", action="store_true")
    args = parser.parse_args()
    catalog = {
        r["issue"]: r for r in rows(HARD / "catalogue.csv.gz") if r["issue"] in TARGET
    }
    compare("subjects", subjects(catalog), args.save)
    if args.cache:
        compare("hints", cues(args.cache, catalog), args.save)
    validate_cues()
    check_matrix()
    preflight()
    print("Verified four hard cases, matrices, paired contrasts and consumer paths.")


if __name__ == "__main__":
    main()
