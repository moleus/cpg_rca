"""Aggregate verified local results. No source, DOT, application data or logs."""
import json
from pathlib import Path
import sys
from release import digest, files, sha


def read(name):
    return json.loads(Path(name + ".json").read_bytes())


def main():
    assert not sys.flags.optimize
    labels = ["control", "on1", "on2", "off"]
    rows = [read(key) for key in labels]
    control = files(Path("control"))
    source = sha(Path("dot/export.dot").read_bytes())
    for label, row in zip(labels, rows):
        assert row["label"] == label and row["exit_code"] == 0
        assert row["event_count"] == int(label.startswith("on"))
        assert row["dot_sha256"] == source and row["counts"] == rows[0]["counts"]
        assert row["tree_sha256"] == digest(control) and files(Path(label)) == control
        assert row["files"] == len(control) == 64
    suites = []
    for suffix, pair in [("", "4.0.1/3.3.2"), ("-pp", "4.0.1/3.1.2"), ("-dot", "4.0.0/3.3.2")]:
        cli = read("smoke" + suffix)
        loader = read("checks" + suffix)
        assert cli["pydot_pyparsing"] == loader["versions"] == pair
        assert cli["tree_sha256"] == read("smoke")["tree_sha256"]
        assert loader["concurrent"]["peak_simultaneous"] == 1
        assert sum(loader["good_and_late_error"].values()) == 2
        suites.append(dict(cli=cli, loader=loader))
    def sources(root):
        return {k: v for k, v in files(Path(root)).items() if "__pycache__" not in k}

    assert sources("base") == sources("reverted")
    paths = [Path(__file__).with_name("integration.patch"),
             Path("base/builder.py"), Path("ba/builder.py"), Path("ba/src/offline/dot.py")]
    hashes = {p.name if p.is_absolute() else str(p): sha(p.read_bytes()) for p in paths}
    print(json.dumps(dict(sha256=hashes, release=rows, small=suites),
                     sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
