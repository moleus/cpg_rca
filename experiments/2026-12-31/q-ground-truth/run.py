"""Reproduce the whole audit into a fresh output directory."""
import argparse
from pathlib import Path

from evidence import read_inputs, require, save
import interventions
import mapping
import published
import sensitivity


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--fetch", action="store_true", help="download missing pinned public inputs")
    args = parser.parse_args()
    require(not args.out.exists(), "choose a fresh output path")
    data = read_inputs(args.cache, args.fetch)
    args.out.mkdir(parents=True)
    records = mapping.run(data)
    save(records, args.out / "snapshots.json")
    actual, fixture, scenarios = published.check(data, records)
    save(actual, args.out / "published-actual.json")
    save(scenarios, args.out / "conditional-B.json")
    save(fixture, args.out / "published-synthetic.json")
    save(sensitivity.run(), args.out / "synthetic.json")
    print("verified inputs, mapped 7 snapshot pairs, re-counted published rows", flush=True)
    for initial, name in [(True, "first-pass"), (False, "extended")]:
        result = interventions.run(data, initial=initial)
        save(result, args.out / (name + ".json"))
        rows = [r for batch in result.values() for r in batch["trials"]]
        print(name, len(rows), "variants,", sum(r["compile"] == "ok" for r in rows), "built", flush=True)


if __name__ == "__main__":
    main()
