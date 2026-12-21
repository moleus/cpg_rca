"""Reproduce the full compiler inventory with a separate, read-only carrier observer."""
import base64
import csv
import hashlib
import json
import os
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path
from typing import NamedTuple

from worker import Worker

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
BASE = RESULTS / "fifteenth"
EXPR = {"read", "write", "local", "literal", "call", "op"}
FAMILIES = ("list", "array", "buffer")


class Node(NamedTuple):
    path: str
    line: int
    owner: int
    kind: str
    value: str
    decl: int


class Bridge(NamedTuple):
    family: str
    owner: int
    decl: int
    write: int
    read: int
    src: int
    dst: int
    end: int
    start: int


class Site(NamedTuple):
    id: int
    owner: int
    line: int
    level: str
    parts: tuple


def build(dest):
    """Compile the observer only, in a fresh directory, against the saved analysis classes."""
    original = Path(os.environ["WHOLE_CLASSES"])
    assert dest.resolve() != original.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    data = (original / "Whole.java").read_bytes()
    assert hashlib.sha256(data).hexdigest() == "1e7d90a5213ff3605a36e42cfe802bf8880d618bad3970e0ee9369c089006b10"
    src = data.decode()
    child = (HERE / "VariableCoverage.java").read_text()
    assert src.count("new VariableCoverage(") == child.count("final class VariableCoverage") == 1
    (dest / "Whole.java").write_text(src.replace("new VariableCoverage(", "new CarrierProbe("))
    (dest / "VariableCoverage.java").write_text(child.replace("final class VariableCoverage", "class VariableCoverage"))
    subprocess.run(["java", "-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                    "-implicit:none", "-sourcepath", "/nonexistent-whole-graph-empty",
                    "-cp", original, "-d", dest, dest / "Whole.java", dest / "VariableCoverage.java",
                    HERE / "CarrierProbe.java"], check=True)
    return os.pathsep.join(map(str, (dest, original)))


def worker_for(cp):
    prev = os.environ["WHOLE_CLASSES"]
    worker = Worker(heap=4608, cpus=2, extra=True, log_info=True)
    try:
        os.environ["WHOLE_CLASSES"] = cp
        worker.open()
    finally:
        os.environ["WHOLE_CLASSES"] = prev
    return worker


class Scan:
    def __init__(self, worker, files, seeds, prod, dump=False):
        self.nodes = [None]
        self.sites, self.methods, self.calls = {}, {}, {}
        self.bridges = []
        self.edges, self.routes = defaultdict(list), defaultdict(dict)
        self.tags = {}
        self.edge_count = 0
        self.dump = dump
        self.stats = worker.run(files, seeds, prod, self.accept, dump=dump)
        assert len(self.sites) == self.stats["logs"]
        assert len(self.methods) == self.stats["methods"]
        if dump:
            assert self.edge_count == self.stats["edges"] and not self.tags
            assert len(self.nodes) == self.stats["nodes"] + 1
            for b in self.bridges:
                assert self.nodes[b.decl].kind == "local"
                assert all(self.nodes[i].owner == b.owner for i in (b.decl,b.write,b.read,b.src,b.dst))
                assert b.end <= b.start
                self.edges[b.src].append((b.dst, b.family, b.write))
        for site in self.sites:
            a, b = (self.routes[site, mask] for mask in (0, 1))
            assert all(i in b and b[i] <= d for i, d in a.items())

    def accept(self, raw):
        if raw[:2] not in (b"K\t", b"Y\t", b"B\t", b"N\t", b"E\t", b"I\t", b"J\t", b"R\t"):
            return
        kind, *s = raw.decode().rstrip("\n").split("\t")
        if kind == "K":
            site = Site(*map(int,s[:3]),s[3],tuple(base64.b64decode(v).decode() for v in s[4].split(",") if v))
            assert site.id not in self.sites
            self.sites[site.id] = site
        elif kind == "Y":
            root, augmented, method, steps = map(int,s)
            assert root in self.sites and steps > 0 and method not in self.routes[root,augmented]
            self.routes[root,augmented][method] = steps
        elif kind == "B":
            self.bridges.append(Bridge(s[0],*map(int,s[1:])))
        elif kind == "R":
            self.methods[int(s[0])] = s[1]
        elif kind == "N":
            assert len(self.nodes) == int(s[0]) and len(s) == 7
            self.nodes.append(Node(s[1],int(s[2]),int(s[3]),s[4],s[5],int(s[6])))
        elif kind == "E":
            self.edge_count += 1
            tag = self.tags.pop(self.edge_count, 0)
            assert bool(tag) == (s[2] in ("argument","return"))
            self.edges[int(s[0])].append((int(s[1]),s[2],tag))
        elif kind == "I":
            assert int(s[0]) == self.edge_count + 1
            self.tags[int(s[0])] = int(s[1])
        elif kind == "J":
            self.calls[int(s[0])] = tuple(map(int,s[1:]))


def verify_graph(scan, receipt, census, seeds):
    assert receipt["manifest"] == census["java_manifest_sha256"]
    assert receipt["parent"] == census["parent"]
    assert receipt["roots_sha256"] == hashlib.sha256(json.dumps(seeds,sort_keys=True).encode()).hexdigest()
    stats = scan.stats
    assert stats["parsed"] == int(census["regular_java"])
    for name in ("parsed","methods","nodes","edges","digest","logs","syntax","diagnostics",
                 "visited_values","visited_receiver","sourceInvocations","frameCalls"):
        assert str(stats[name]) == receipt[name], (name,stats[name],receipt[name])
    assert stats["edges"] == sum(v for k,v in stats.items() if k.startswith("edge_"))
    assert not stats.get("varRepeatedSyntax",0)


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def write(path, records):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=records[0], lineterminator="\n")
        w.writeheader()
        w.writerows(records)


def canonical(level):
    return {"WARN": "WARNING"}.get(level, level)


def tokens(text):
    return re.findall(r"[a-z0-9]+",text.lower())


def chunks(parts):
    # Exclude placeholders and punctuation. Require at least two words and
    # eight alphanumerics in one fragment, plus ordered matching of all other words.
    out = []
    for part in parts:
        for chunk in re.split(r"\{\d*\}|%(?:\d+\$)?[sdf]",part):
            words = tokens(chunk)
            if words:
                out.append(words)
    return out


def match_fragments(text, pieces):
    groups = chunks(pieces)
    if not any(len(w) >= 2 and sum(map(len,w)) >= 8 for w in groups):
        return False
    words = tokens(text)
    cursor = 0
    for part in groups:
        for pos in range(cursor,len(words)-len(part)+1):
            if words[pos:pos+len(part)] == part:
                cursor = pos+len(part)
                break
        else:
            return False
    return True


def select(log, sites):
    m = re.search(r"\b(DEBUG|WARN(?:ING)?|INFO|SEVERE|ERROR|TRACE|FATAL)\b",log)
    if not m:
        return "missing_level", (), ()
    level = canonical(m[1])
    literal = tuple(s.id for s in sites if match_fragments(log[m.end():], s.parts))
    hits = tuple(s.id for s in sites if s.id in literal and canonical(s.level) == level)
    status = "unique" if len(hits) == 1 else "ambiguous" if hits else "no_match"
    return status, literal, hits


def scan_issue(worker, key, dump=False):
    from atlas.ninth_graph import wave, observations, sources, production_for, prod
    assert wave == "fifteenth"
    census = next(r for r in read(HERE.parent/"results/fifteenth-census.csv") if r["issue"] == key)
    meta = next(r for r in read(BASE/"graphs.csv") if r["issue"] == key and r["view"] == "all")
    seeds = observations(key,"all")
    try:
        g = Scan(worker, sources(census), seeds, production_for(wave, prod), dump)
    except BaseException:
        worker.proc.terminate()
        raise
    verify_graph(g, meta, census, seeds)
    return g, meta
