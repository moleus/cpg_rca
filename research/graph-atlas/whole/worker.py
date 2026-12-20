"""Protocol and compiler worker. This module has no access to the labels or ranking."""

import gzip
import json
import os
import re
import struct
import subprocess
from pathlib import Path

work = Path(os.environ["RUN"])
modes = ("values", "receiver", "wide", "log", "exact", "calls", "backcall", "bothcall")
scopes = ("selected", "production", "all")


def encode(raw):
    if isinstance(raw, str):
        raw = raw.encode()
    return struct.pack(">I", len(raw)) + raw


def sequence(keys):
    return struct.pack(">I", len(keys)) + b"".join(encode(k) for k in keys)


def frame_projection(k):
    if not k:
        return []
    data = json.loads((Path(os.environ["ATLAS"]) / "eighth-frames.json").read_text())
    lines = []
    for text in data.get(k, []):
        m = re.search(r"\.([\w$<>]+)\(([\w$]+)\.java:(\d+)\)", text)
        if m:
            lines.append(f"{m[2]}\t{m[1]}\t{m[3]}")
    return lines


def roots(k):
    data = json.loads(
        gzip.decompress((work / "input" / (k + ".roots.gz")).read_bytes())
    )
    data["lines"] = frame_projection(k)
    return data


def files_for(files, scope, selected, prod):
    assert set(selected) <= files.keys()
    if scope == "selected":
        return {k: files[k] for k in sorted(selected)}
    if scope == "production":
        return {k: v for k, v in files.items() if prod(k)}
    assert scope == "all"
    return files


class Worker:
    def __init__(
        self, heap=4096, cpus=2, signatures=None, detail=False, extra=False, log_info=False
    ):
        self.log_info = log_info
        self.extra = extra
        self.detail = detail
        self.signatures = signatures
        self.heap = heap
        self.cpus = cpus
        self.proc = None

    def open(self):
        if self.proc is None or self.proc.poll() is not None:
            self.proc = subprocess.Popen(
                [
                    "java",
                    f"-Xmx{self.heap}m",
                    "-Xss4m",
                    *(["-Dwhole.detail=true"] if self.detail else []),
                    *(["-Dwhole.extra=true"] if self.extra else []),
                    *(["-Dwhole.logInfo=true"] if self.log_info else []),
                    *(
                        ["-Dwhole.placebo=true"]
                        if os.getenv("WHOLE_PLACEBO") == "1"
                        else []
                    ),
                    f"-XX:ActiveProcessorCount={self.cpus}",
                    "-XX:+UseParallelGC",
                    *(
                        [f"-Dwhole.signatures={self.signatures}"]
                        if self.signatures
                        else []
                    ),
                    "-cp",
                    str(os.getenv("WHOLE_CLASSES", work / "classes")),
                    "Whole",
                ],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                bufsize=1 << 20,
            )
        return self.proc

    def close(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.stdin.close()
            self.proc.wait(timeout=45)
            self.proc.stdout.close()

    def run(self, files, seeds, prod, write, dump=False):
        proc = self.open()
        assert files
        proc.stdin.write(bytes([2 if dump else 1]))
        for field in ("anchors", "stack", "lines"):
            proc.stdin.write(sequence(seeds.get(field, [])))
        proc.stdin.write(struct.pack(">I", len(files)))
        for path, raw in sorted(files.items()):
            proc.stdin.write(encode(path))
            proc.stdin.write(struct.pack(">I", int(prod(path))))
            proc.stdin.write(encode(raw))
        proc.stdin.flush()
        visited = set()
        stats = {}
        diagnostics = {}
        methods = 0
        declared = 0
        observed = 0
        invokes = 0
        while True:
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError(("compiler terminated", proc.poll()))
            write(line)
            if line.startswith(b"F\t"):
                _, name, n, _body, calls, nodes = line.decode().rstrip("\n").split("\t")
                assert name not in visited
                visited.add(name)
                declared += int(n)
                observed += int(nodes)
                invokes += int(calls)
            elif line.startswith(b"R\t"):
                methods += 1
                assert int(line.split(b"\t", 2)[1]) == methods
            elif line.startswith((b"S\t", b"X\t")):
                kind, k, v = line.decode().strip().split("\t")
                (stats if kind == "S" else diagnostics)[k] = int(v)
            elif line.startswith(b"D\t"):
                stats["digest"] = line.decode().strip().split("\t")[1]
                break
        assert visited == files.keys()
        assert methods == declared == stats["methods"]
        assert observed == stats["nodes"]
        assert sum(diagnostics.values()) == stats["syntax"] + stats["diagnostics"]
        stats.update(parsed=len(visited), sourceInvocations=invokes)
        return stats
