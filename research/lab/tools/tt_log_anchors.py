"""Tie Train Ticket log statements to remote calls of the same Java method, without Joern.

Usage: python -m research.lab.tools.tt_log_anchors <train-ticket checkout> <output.json>
An anchor is (service, constant prefix of a LOGGER message, target services whose URL
literal occurs in the same method body). It approximates "log site near an RPC on a
FLOW path" with method scope and regular expressions. Telemetry is not used.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys

URL = re.compile(r"https?://(ts-[a-z0-9-]+)(?::\d+)?")
LOG = re.compile(r"LOGGER\s*\.\s*(info|warn|error|debug)\s*\(\s*\"((?:[^\"\\]|\\.)*)\"")


def method_bodies(text: str):
    """Yield (start line, body text) of blocks at brace depth 2 (methods of a top-level class)."""
    depth, start, in_string, escape = 0, None, False, False
    line = 1
    for index, char in enumerate(text):
        if char == "\n":
            line += 1
        if in_string:
            escape = (char == "\\") and not escape
            if char == '"' and not escape:
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
            if depth == 2:
                start = (index, line)
        elif char == "}":
            if depth == 2 and start is not None:
                yield start[1], text[start[0]:index]
                start = None
            depth -= 1


def scan(root: Path) -> list:
    anchors, seen = [], set()
    for service in sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith("ts-")):
        for path in sorted(service.rglob("*.java")):
            for first_line, body in method_bodies(path.read_text(errors="replace")):
                targets = sorted({t for t in URL.findall(body) if t != service.name})
                if not targets:
                    continue
                for level, message in LOG.findall(body):
                    prefix = message.split("{}")[0].strip()
                    if len(prefix) < 12:
                        continue
                    key = (service.name, prefix, tuple(targets))
                    if key not in seen:
                        seen.add(key)
                        anchors.append({"service": service.name, "prefix": prefix, "targets": targets, "level": level,
                                        "where": f"{path.relative_to(root)}:{first_line}"})
    return anchors


def main(root: str, output: str):
    anchors = scan(Path(root))
    commit = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    payload = {"system": "tt", "repository": "https://github.com/FudanSELab/train-ticket", "commit": commit,
               "source": "LOGGER messages and URL literals inside the same Java method; regular expressions only, "
                         "no CPG and no telemetry.", "anchors": anchors}
    Path(output).write_text(json.dumps(payload, indent=1) + "\n")
    print(len(anchors), "anchors;", len({a["service"] for a in anchors}), "caller services;",
          len({t for a in anchors for t in a["targets"]}), "target services")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
