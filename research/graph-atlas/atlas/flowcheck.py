import csv
from .data import root
from .report import read, save


def load(name, fields):
    with (root / (name + ".csv")).open() as f:
        reader = csv.reader(f)
        next(reader)
        return [dict(zip(fields.split(), row, strict=True)) for row in sorted(reader)]


def main():
    state = load("State", "owner field writer written reader accessed")
    data = load("Transfer", "parameter parameter_line field read_line")
    keep = {
        r["field"]
        for r in state
        if r["owner"] == "org.apache.jute.BinaryInputArchive"
        and r["reader"] == "checkLength"
        and r["writer"] == "BinaryInputArchive"
    }
    assert keep == {"extraMaxBufferSize", "maxBufferSize"}
    assert (
        len(data) == 2
        and all(r["parameter"] == r["field"] for r in data)
        and {r["field"] for r in data} == keep
    )
    events = read("runtime")
    for row in events:
        if row["revision"] == "parent" and row["case"].startswith("jute"):
            for name in keep:
                target = "org/apache/jute/BinaryInputArchive." + name
                assert (
                    0
                    <= row["edges"].find("write " + target)
                    < row["edges"].find("read " + target)
                )
    save("codeql-state", state)
    save("codeql-transfer", data)


if __name__ == "__main__":
    main()
