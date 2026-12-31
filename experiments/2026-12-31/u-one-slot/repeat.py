"""Fresh Java frontend run on one deterministic snapshot per selected project."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from cohort import ROOT, PINS, save
from predict import predict


def main():
    inputs = json.loads((ROOT / "blind" / "inputs.json").read_bytes())
    chosen = set()
    for project in sorted(PINS):
        snaps = sorted({case["snapshot"] for case in inputs.values() if case["project"] == project})
        if snaps:
            chosen.add(snaps[0])
    selected = {k: case for k, case in inputs.items() if case["snapshot"] in chosen}
    report = dict(snapshots=len(chosen), queries=len(selected))
    with tempfile.TemporaryDirectory(dir=ROOT) as temp:
        run = Path(temp)
        for snap in sorted(chosen):
            shutil.copytree(ROOT / "blind" / snap, run / "blind" / snap)
        save(run / "blind" / "inputs.json", selected)
        subprocess.run(["sh", "extract.sh"], env=dict(os.environ, WORK=temp), check=True)
        predict(run / "blind", run / "graphs", run / "frozen")
        def same(folder, name):
            return (ROOT / folder / name).read_bytes() == (run / folder / name).read_bytes()
        report["same_graph"] = sum(same("graphs", s + ".json") for s in chosen)
        report["same_prediction"] = sum(same("frozen", k + ".pred") for k in selected)
    print(report)
    save(ROOT / "repeat.json", report)


if __name__ == "__main__":
    main()
