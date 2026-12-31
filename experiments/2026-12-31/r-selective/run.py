"""Reproduce the recorded split(s) offline using the Python standard library."""

import argparse
import hashlib
import json
from pathlib import Path

from evaluation import evaluate, verdict
from simulation import CFG, ROOT, families


def rounded(value):
    if isinstance(value, float):
        return round(value, 8)
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return value


def experiment(split):
    ranges = [set(families(s)) for s in ("train", "dev", "test")]
    if len(set.union(*ranges)) != sum(map(len, ranges)):
        raise ValueError("Family split overlap")
    files = ("PROTOCOL.md", "protocol.json", "gate.py", "simulation.py", "evaluation.py", "run.py")
    output = {"synthetic_only": True, "split": split,
              "source_sha256": {f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in files}}
    worlds = CFG["worlds"] if split == "test" else ["reference"]
    results = {w: evaluate(split, w) for w in worlds}
    if split == "test":
        for key in ("gate_inputs_and_text", "labels"):
            if results["reference"]["sha256"][key] != results["stale"]["sha256"][key]:
                raise ValueError("Stale control changed a fixed input")
        output["decision"] = verdict(results)
    output["worlds"] = results
    return json.dumps(rounded(output), sort_keys=True, indent=2, allow_nan=False) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("split", choices=["train", "dev", "test", "all"])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path, help="write new results, refusing existing files")
    mode.add_argument("--check", action="store_true", help="compare against checked-in output")
    args = parser.parse_args()
    for split in (["train", "dev", "test"] if args.split == "all" else [args.split]):
        payload = experiment(split).encode()
        if args.check:
            if payload != (ROOT / "results" / f"{split}.json").read_bytes():
                raise SystemExit(f"{split} differs from the reference")
        else:
            args.out.mkdir(exist_ok=True, parents=True)
            with (args.out / f"{split}.json").open("xb") as target:
                target.write(payload)
        print(split, hashlib.sha256(payload).hexdigest())


if __name__ == "__main__":
    main()
