"""Build the pre-specified name matches only. No labels or graph links used here."""

import gzip
import json
import re
import sqlite3
import sys
import zlib
from functools import lru_cache
from pathlib import Path

# Prefer the shared deep/replay.py when importing learning.features.
sys.path.insert(0, str(Path.cwd()))
from scope import FRESH, TMP, tree  # isort: skip

from learning import BASE, features, records
from study import choose

OUT = Path(__file__).resolve().parent
TOKENS = re.compile(rb"([A-Za-z0-9_$]+)(?:\s*(\())?")


def tokens(raw):
    words = set()
    parens = set()
    for word, opened in TOKENS.findall(raw):
        words.add(word)
        if opened:
            parens.add(word)
    return words, parens


def vote(v, offset, key, text, weight):
    owner, name = key
    words, parens = text
    present = owner in words
    opened = name in parens
    if present:
        v[offset] += weight
    if name in words:
        v[offset + 1] += weight
    if opened:
        v[offset + 2] += weight
        if present:
            v[offset + 3] += weight


def make():
    @lru_cache(maxsize=10)
    def db(repo):
        path = TMP / (repo + ".sqlite")
        return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)

    @lru_cache(maxsize=384)
    def source(repo, sha):
        compressed, raw = (
            db(repo)
            .execute("select source,defs from blobs where sha=?", (sha,))
            .fetchone()
        )
        data = zlib.decompress(compressed)
        decls = {
            lo: (hi, (owner.encode(), name.encode()))
            for owner, name, _, _, _, lo, hi in json.loads(zlib.decompress(raw))
        }
        return data, decls, tokens(data)

    @lru_cache(maxsize=1536)
    def method(repo, sha, byte):
        data, decls, file_tokens = source(repo, sha)
        end, key = decls[byte]
        return key, tokens(data[byte:end]), file_tokens

    base = BASE / "fresh" if FRESH else BASE
    for counter, item in enumerate(records(base, "features")):
        if not counter % 100:
            print("tickets", counter, flush=True)
        pool = [k for k, _, _ in features(item)]
        weights = choose(item["sites"])[0]["anchor"]
        rows = []
        if weights:
            files = tree(item)
            paths = list(files)

            def lookup(k, paths=paths, files=files, item=item):
                f, b = k
                assert item["paths"][str(f)] == paths[f]
                return method(item["repo"], files[paths[f]], b)

            sites = [(*lookup(k), w) for k, w in sorted(weights.items())]
            for k in pool:
                key, met, file = lookup(k)
                scores = [0.0] * 16
                for name, at, where, w in sites:
                    vote(scores, 0, name, met, w)
                    vote(scores, 4, name, file, w)
                    vote(scores, 8, key, at, w)
                    vote(scores, 12, key, where, w)
                if any(scores):
                    rows.append([*k, *[[j, v] for j, v in enumerate(scores) if v]])
        yield [item["issue"], len(pool), rows]


def main():
    name = "fresh" if FRESH else "original"
    with gzip.GzipFile(
        filename=str(OUT / (name + "_names.jsonl.gz")), mode="wb", mtime=0
    ) as f:
        for entry in make():
            f.write((json.dumps(entry, separators=(",", ":")) + "\n").encode())


if __name__ == "__main__":
    main()
