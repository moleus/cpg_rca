"""Exercise three isolated Java fragments with controlled data and event order."""

import os
import sys
from pathlib import Path

from atlas.synapse_trial import execute, load
from whole.stored_graphs import read, sha, write

OUT = Path("whole/results/storage-trial")
PINS = {
    "MYRIAD-135": (
        "myriad-scheduler/src/main/java/com/ebay/myriad/scheduler/event/handlers/ResourceOffersEventHandler",
        "de5211d5ee52d804bba0969f6dc74809efe6c791",
        "1ca9ec0b6467c3cba7bde6b6e5d2179bc01d5a2b",
    ),
    "GUACAMOLE-942": (
        "extensions/guacamole-auth-jdbc/modules/guacamole-auth-jdbc-base/src/main/java/org/apache/guacamole/auth/jdbc/tunnel/AbstractGuacamoleTunnelService",
        "383ef3a9b4cf9a078dc8aa4eb9e416415b5708e1",
        "6687eb36dd2160b4de84b2bdd2b4e3292c700dcf",
    ),
    "HAWQ-1042": (
        "pxf/pxf-api/src/main/java/org/apache/hawq/pxf/api/utilities/ColumnDescriptor",
        "a2bc8fec72c363b26fa5568270fe88894a9c6875",
        "7ae15e4eafb0f5e448326596bf08f9a9b7efd4a7",
    ),
}


def materialize(root, revision):
    inputs = {r["issue"]: r for r in read(Path("results/twentieth-pairs.csv"))}
    fix = revision == "fix"

    def source(key):
        pair = inputs[key]
        name, parent, child = PINS[key]
        return load(root / (pair["repo"] + ".git"), pair[revision], name, child if fix else parent, package="")

    offer = source("MYRIAD-135")
    connections = source("GUACAMOLE-942")
    copy = source("HAWQ-1042")
    snippets = {
        "KEYS": offer[66:70] if fix else [],
        "DEFAULTS": offer[182:188] if fix else offer[176:177],
        "READ": offer[197:200] if fix else offer[186:189],
        "VIEW": connections[627:628] if fix else connections[626:629],
        "IDS": connections[632:635] if fix else connections[636:639],
        "GUARD": connections[642:644] if fix else [],
        "COPY": copy[67:74] if fix else copy[67:70],
    }
    text = Path("runtime/StorageTrial.java.in").read_text()
    for key, lines in snippets.items():
        marker = "@" + key + "@"
        assert text.count(marker) == 1
        text = text.replace(marker, "\n".join(line for line in lines if not line.strip().startswith("//")))
    assert "@" not in text
    return text.encode()


def expected(fix):
    for mask in range(8):
        value = f"{2 if mask & 1 else 0}_{8 if mask & 2 else 0}_{1 if mask & 4 else 0}"
        yield "MYRIAD-135", mask, value if fix or mask == 7 else "null_unbox"
    for event, result in enumerate((-1, -1 if fix else 0, 1, 1)):
        yield "GUACAMOLE-942", event, str(result)
    for size in range(-1, 3):
        value = "absent" if size <= 0 else "independent"
        yield "HAWQ-1042", size, value if fix else "null_dereference"


def run(root, scratch, verify):
    rows = []
    receipts = []
    for revision in ("parent", "fix"):
        data = materialize(root, revision)
        output = execute(data, scratch.resolve(), "StorageTrial")
        assert execute(data, scratch.resolve(), "StorageTrial") == output
        receipts.append({"revision": revision, "code": sha(data), "events": sha(output)})
        for line, (issue, state, result) in zip(output.decode().splitlines(), expected(revision == "fix"), strict=True):
            assert line.split(",") == [issue, str(state), result]
            rows.append({"issue": issue, "revision": revision, "state": str(state), "result": result})
    for name, items in (("events", rows), ("receipts", receipts)):
        path = OUT / (name + ".csv")
        if verify:
            assert read(path) == items
        else:
            assert not path.exists()
            write(path, items)


if __name__ == "__main__":
    assert __debug__ and sys.argv[3:] in ([], ["--verify"])
    os.environ["GIT_NO_REPLACE_OBJECTS"] = "1"
    run(*map(Path, sys.argv[1:3]), bool(sys.argv[3:]))
