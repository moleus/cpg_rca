"""Build a standalone HTML lab from the six public ranking artifacts."""
import argparse
import gzip
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    here = Path(__file__).parent
    records = []
    for path in sorted(args.inputs.glob("offline-*/features.json.gz")):
        for case in json.loads(gzip.decompress(path.read_bytes())):
            names = list(case["services"])
            target = names.index(case["label"]) if case["label"] in names else -1
            ranks = [[rank for _, rank in values] for values in case["services"].values()]
            records.append([case["dataset"][-2:], case["offset"], target, ranks])
    if len(records) != 720:
        raise ValueError(f"Expected two cutoffs on 360 cases, got {len(records)} observations")
    controls = json.loads((here / "restart-control.json").read_text())
    product = json.loads((here / "product-ranks.json").read_text())
    payload = dict(ranks=records, product=product, bug=[r for job in controls.values() for outcomes in job for r in outcomes])
    template = (here / "lab.template.html").read_text()
    args.output.write_text(template.replace("DATA_PAYLOAD", json.dumps(payload, separators=(",", ":"))))


if __name__ == "__main__":
    main()
