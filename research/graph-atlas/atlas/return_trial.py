"""Check two specific source returns and compare parent and fix on controlled inputs."""

import csv
import itertools
import os
import sys
from pathlib import Path

from atlas.synapse_trial import execute, load
from whole.stored_graphs import read, sha, write

OUT = Path("whole/results/return-trial")
CASES = {
    "COCOON-2076": (
        ("core/cocoon-servlet-service/cocoon-servlet-service-impl/src/main/java/"
        "org/apache/cocoon/servletservice/DispatcherServlet"),
        "blockServletCollector", 125, "getBlockServletMap", 62,
        ("728a00d3db0413edd4cc67580c32662d2d7eb60d", 118, 126),
        ("5f795a12e505fe754b2c7a904cd7bf50dc7a5b4b", 122, 129),
    ),
    "WAVE-332": (
        "src/org/waveprotocol/box/server/waveserver/MemorySearchProvider",
        "currentUserWavesView", 133, "createWavesViewToFilter", 110,
        ("abe25de17c544040217cd47a6b61888a73e458b5", 121, 134),
        ("032a0ecff9f27fb61606b567933fd6f9b50bfaf0", 121, 132),
    ),
}


def materialize(root, revision):
    pairs = {r["issue"]: r for r in read(Path("results/nineteenth-pairs.csv"))}
    paths = read(Path("whole/results/nineteenth/variable-census/paths.csv"))
    text = Path("runtime/ReturnTrial.java.in").read_text()
    for issue, (name, var, line, method, caller, parent, fix) in CASES.items():
        rows = [r for r in paths if r["issue"] == issue and r["method"].endswith(" " + method)]
        assert sorted((r["view"], r["mode"]) for r in rows) == list(
            itertools.product(("all", "prior"), ("receiver", "values")))
        for row in rows:
            assert row["steps"] == "2" and row["transfers"] == "yield return"
            points = [p.split("@", 1)[1] for p in row["points"].split(" | ")]
            assert points == [f"{name}.java:{where}/{kind}/{token}" for where, kind, token in (
                (line, "read", var), (parent[1], "result", method), (caller, "call", method))]
        oid, first, last = parent if revision == "parent" else fix
        pair = pairs[issue]
        lines = load(root / (pair["repo"] + ".git"), pair[revision], name, oid, package="")
        fragment = lines[first - 1:last]
        assert method in fragment[0] and fragment[-1].strip() == "}"
        token = "@" + issue.split("-")[0] + "@"
        assert text.count(token) == 1
        text = text.replace(token, "\n".join(fragment))
    return text.encode()


def validate(revision, output):
    rows = list(csv.reader(output.decode().splitlines()))
    assert len(rows) == 7
    cache, views = [], []
    for (kind, event, same, current, reads), change in zip(rows[:3], ("same", "equal", "later")):
        refreshed = revision == "fix" and change == "later"
        assert kind == "cache" and event == change
        assert same == str(not refreshed).lower() and int(reads) == 1 + refreshed
        assert current == str(change == "same" or refreshed).lower()
        cache.append({"revision": revision, "event": event, "same": same, "current": current, "reads": reads})
    for row, (full, edit) in zip(rows[3:], itertools.product((False, True), repeat=2)):
        kind, query, mutate, same, before, after, thrown = row
        alias = revision == "parent" and not full
        assert kind == "view" and query == str(full).lower() and mutate == str(edit).lower()
        assert same == str(alias).lower() and thrown == str(alias and edit).lower()
        assert int(before) == 2 + full and int(after) == int(before) + (alias and edit)
        views.append({"revision": revision, "all": query, "mutate": mutate, "alias": same,
                          "before": before, "after": after, "thrown": thrown})
    return cache, views


def main(root, scratch):
    assert __debug__
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    receipts, cache, views = [], [], []
    for revision in ("parent", "fix"):
        data = materialize(Path(root), revision)
        temp = Path(scratch).resolve()
        output = execute(data, temp, "ReturnTrial")
        assert execute(data, temp, "ReturnTrial") == output
        c, v = validate(revision, output)
        cache.extend(c)
        views.extend(v)
        receipts.append({"revision": revision, "source": sha(data), "output": sha(output), "runs": 2})
    write(OUT / "cache.csv", cache)
    write(OUT / "views.csv", views)
    write(OUT / "replay.csv", receipts)


if __name__ == "__main__":
    main(*sys.argv[1:])
