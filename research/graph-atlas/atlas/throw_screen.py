"""Audit all Java blobs, then measure a cheap lexical exception screen. Never filter on it."""

import csv
import hashlib
import os
import re
from collections import defaultdict
from pathlib import Path

WAVES = ("ninth", "tenth", "eleventh", "twelfth", "thirteenth", "fourteenth")

base = Path("whole/results")
dest = base / "throw-sites"
literal = re.compile(rb'"([^"\\\r\n]*)"')
horizontal = "\t \u00a0\u1680\u180e\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u202f\u205f\u3000"


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def save(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def cohort(wave):
    assert wave in WAVES
    keys = [
        r["issue"] for r in read(base / wave / "eligibility.csv") if r["primary"] == "1"
    ]
    assert (
        len(set(keys))
        == len(keys)
        == dict(zip(WAVES, (32, 41, 45, 26, 9, 79), strict=True))[wave]
    )
    headers = defaultdict(list)
    for r in read(Path("results/exception-headers.csv")):
        if r["wave"] != wave or r["issue"] not in keys or int(r["count"]) == 0:
            continue
        if r["role"] == "suppressed":
            continue
        assert (
            r["role"] in ("cause", "thread", "bare") and len(r["message_sha256"]) == 64
        )
        headers[r["issue"]].append((r["type"], r["role"], r["message_sha256"]))
    return {k: headers[k] for k in keys}


def check(files, obs):
    # This first check deliberately does not decode escapes or interpret syntax.
    byname = defaultdict(set)
    for t, _, h in obs:
        byname[t.split(".")[-1].encode()].add(h)
    with_name = coincide = 0
    if byname:
        for raw in files.values():
            possible = set().union(*(h for name, h in byname.items() if name in raw))
            if not possible:
                continue
            with_name += 1
            if any(
                hashlib.sha256(
                    v.decode("utf8", "replace").strip(horizontal).encode()
                ).hexdigest()
                in possible
                for v in literal.findall(raw)
            ):
                coincide += 1
    return with_name, coincide


def main():
    from .ninth_graph import by_key, sources, wave

    census = by_key(wave + "-census")
    records = []
    for k, obs in cohort(wave).items():
        r = census[k]
        files = sources(r)
        named, matches = check(files, obs)
        records.append(
            {
                "wave": wave,
                "issue": k,
                "repo": r["repo"],
                "parent": r["parent"],
                "tree": r["tree"],
                "manifest": r["java_manifest_sha256"],
                "files": len(files),
                "size": sum(map(len, files.values())),
                "headers": len(obs),
                "causes": sum(z[1] == "cause" for z in obs),
                "type_files": named,
                "coincident_files": matches,
            }
        )
        print(wave, k, len(files), len(obs), matches, flush=True)
        del files
    save(Path(os.environ["THROW_CACHE"]) / wave / "screen.csv", records)


if __name__ == "__main__":
    main()
