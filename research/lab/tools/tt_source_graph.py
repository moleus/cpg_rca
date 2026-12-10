"""Derive the Train Ticket service dependency graph from source text, without Joern.

Usage: python -m research.lab.tools.tt_source_graph <train-ticket checkout> <output.json>
An edge A -> B exists when Java code of service A holds a URL literal with host B,
or the Spring configuration of A names a datastore host. Telemetry is not used.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys

URL = re.compile(r"https?://(ts-[a-z0-9-]+)(?::\d+)?")
HOST = re.compile(r"\b(ts-[a-z0-9-]+-(?:mongo|mysql|redis))\b")


def scan(root: Path) -> dict:
    edges, evidence = {}, {}
    for service in sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith("ts-")):
        targets = {}
        for path in sorted(service.rglob("*")):
            if not path.is_file() or path.suffix not in (".java", ".yml", ".yaml", ".properties"):
                continue
            pattern = URL if path.suffix == ".java" else HOST
            for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
                if path.suffix == ".java" and line.lstrip().startswith(("//", "*")):
                    continue
                for target in pattern.findall(line):
                    if target != service.name:
                        targets.setdefault(target, f"{path.relative_to(root)}:{number}")
        if targets:
            edges[service.name] = sorted(targets)
            evidence[service.name] = targets
    return {"edges": edges, "evidence": evidence}


def main(root: str, output: str):
    result = scan(Path(root))
    commit = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    payload = {"system": "tt",
               "source": "URL literals in Java code and datastore hosts in Spring configuration of "
                         "FudanSELab/train-ticket; regular expressions only, no CPG and no telemetry.",
               "repository": "https://github.com/FudanSELab/train-ticket", "commit": commit, **result}
    Path(output).write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n")
    print(len(result["edges"]), "callers,", sum(len(v) for v in result["edges"].values()), "edges")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
