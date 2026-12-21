"""Restrict the prediction loop's Python file reads and external commands."""

import os
import sys
from pathlib import Path

from .ninth_graph import cache  # Shared collection module is initialized before monitoring.
from .sixteenth_predict import FOLDER, WAVE, choice, predictions, transfer


def run():
    body = Path(os.environ["BODY_CACHE"])
    root = choice.ROOT
    src = body / WAVE / "source.csv"
    keys = set(transfer.indexed(src))
    census = root.parents[1] / "results/sixteenth-census.csv"
    pins = transfer.indexed(census)
    commands = {("shasum", "-a", "256", "-c", "results/sixteenth-lock.sha256")}
    for k in keys:
        pin = pins[k]
        git = ("git", "-C", str(cache / (pin["repo"] + ".git")))
        commands.update({
            git + ("rev-parse", pin["parent"] + "^{tree}"),
            git + ("ls-tree", "-rz", "--full-tree", pin["tree"]),
            git + ("cat-file", "--batch"),
        })
    allowed = {
        src, census, FOLDER / "methods.tsv.xz", root / "transfer/policy.json",
        body / "sixteenth-observed.gz", *(body / WAVE / (k + ".npz") for k in keys),
        *(root / m / "future/weights.csv" for m in transfer.FAMILIES),
    }
    allowed = {p.resolve() for p in allowed}
    opened = set()
    collecting = True

    def audit(event, args):
        if not collecting:
            return
        if event == "open" and isinstance(args[0], (str, bytes)):
            p = Path(os.fsdecode(args[0])).resolve()
            if p.suffix in {".csv", ".gz", ".xz", ".npz", ".tsv", ".json", ".db", ".zst", ".zip"}:
                if p not in allowed:
                    raise RuntimeError(f"Unexpected data input {p}")
                opened.add(p)
        if event == "subprocess.Popen":
            if tuple(map(os.fsdecode, args[1])) not in commands:
                raise RuntimeError("Unexpected subprocess")

    sys.addaudithook(audit)
    receipts = [row for key, rows, scores, _ in predictions()
                for row in transfer.receipt(key, rows, scores)]
    collecting = False
    assert opened == allowed
    assert choice.read(FOLDER / "predictions.csv") == [
        {k: str(v) for k, v in r.items()} for r in receipts
    ]
    print(len(opened), "inputs", len(receipts), "score receipts verified")


if __name__ == "__main__":
    run()
