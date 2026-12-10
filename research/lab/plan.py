"""Print the GitHub Actions matrix for the experiments named in research/lab/RUN."""
from __future__ import annotations

import json
from pathlib import Path

from research.lab.core import list_experiments


def main():
    lines = (Path(__file__).parent / "RUN").read_text().splitlines()
    wanted = {token for line in lines for token in line.split("#")[0].split()}
    pairs, datasets = [], set()
    for module in list_experiments():
        if module.META["id"] in wanted or "all" in wanted:
            for dataset in module.META["datasets"]:
                extra = [name for name in module.META.get("extra", []) if name != dataset]
                pairs.append({"exp": module.META["id"], "dataset": dataset, "extra": " ".join(extra),
                              "artifacts": bool(module.META.get("artifacts"))})
                datasets.update([dataset, *extra])
    print("pairs=" + json.dumps(pairs))
    print("datasets=" + json.dumps(sorted(datasets)))


if __name__ == "__main__":
    main()
