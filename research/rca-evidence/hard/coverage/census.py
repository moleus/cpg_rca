"""Compute per-snapshot multiplicities for EVERY call, without using any patch labels."""

import sys
import time
import zlib

import numpy as np

from common import (
    BLOCK,
    LOGNAMES,
    SKIP,
    WORK,
    cohort,
    connect,
    decode,
    tree,
    was_body,
    write,
)


def aggregate(rows):
    signatures = {}
    blobs = {}
    for sha, packed_src, defs, calls, sites, err in connect(rows[0]).execute(
        "select * from blobs"
    ):
        src = zlib.decompress(packed_src)
        defs, calls, sites = map(decode, (defs, calls, sites))
        did = []
        bid = []
        cid = []
        params = 0
        for d in defs:
            sig = tuple(d[:3])
            ix = signatures.setdefault(sig, len(signatures))
            did.append(ix)
            if was_body(src, d):
                bid.append(ix)
            params += d[2]
        offsets = set()
        logged = 0
        for mid, _, offset, owner, method, n in calls:
            sig = (owner, method, n)
            cid.append(signatures.setdefault(sig, len(signatures)))
            offsets.add((mid, offset))
            logged += int(n > 0 and method.lower() in LOGNAMES)
        indexable = sum(
            any(
                len(c) >= 2 and len(" ".join(c[:2])) >= 10 and len(" ".join(c)) >= 12
                for c in s[4]
            )
            for s in sites
        )
        blobs[sha] = (
            np.array(did, np.int32),
            np.array(bid, np.int32),
            np.array(cid, np.int32),
            [
                int(not err),
                int(bool(did)),
                params,
                len(cid) - len(offsets),
                logged,
                len(sites),
                indexable,
            ],
        )
    print("index", rows[0]["repo"], len(signatures), len(blobs), flush=True)
    broad = {}
    weak = []
    owners = []
    arity = []
    skip = []
    block = []
    for owner, m, n in signatures:
        weak.append(broad.setdefault((m, n), len(broad)))
        owners.append(bool(owner))
        arity.append(n)
        skip.append(m in SKIP)
        block.append(len(m) < 4 or m in BLOCK)
    weak = np.array(weak, np.int32)
    owners = np.array(owners, bool)
    skip = np.array(skip, bool)
    block = np.array(block, bool)
    arity = np.array(arity, np.int32)
    N = len(signatures)
    del signatures, broad
    for case in rows:
        selected = [blobs[sha] for sha in tree(case)]
        d, b, c, extra = zip(*selected)
        defs = np.bincount(np.concatenate(d), minlength=N)
        bodies = np.bincount(np.concatenate(b), minlength=N)
        calls = np.bincount(np.concatenate(c), minlength=N)
        active = np.flatnonzero(calls)
        weakdefs = np.bincount(weak, weights=defs)[weak[active]]
        weakbodies = np.bincount(weak, weights=bodies)[weak[active]]
        count = calls[active]
        args = count * arity[active]
        own = owners[active]
        raw = defs[active]
        ds = np.where(own, raw, 0)
        denied = skip[active]
        banned = block[active]
        strong = ~denied & (ds > 0) & (ds <= 4)
        one = strong & (ds == 1)
        body = one & (bodies[active] == 1)
        many = strong & (ds >= 2)
        fallback = ~denied & (ds == 0) & ~banned & (weakdefs > 0) & (weakdefs <= 2)
        fb1 = fallback & (weakdefs == 1)
        fb2 = fallback & (weakdefs == 2)
        ok = strong | fallback
        absent = ~denied & (weakdefs == 0)
        rejected = ~denied & (ds == 0) & banned & (weakdefs > 0)
        cap = ~denied & (ds > 4)
        loosecap = ~denied & (ds == 0) & ~banned & (weakdefs > 2)

        def number(mask, count=count):
            return int(np.dot(count, mask))

        row = {
            "issue": case["key"],
            "repo": case["repo"],
            "split": case["split"],
            "files": len(selected),
        }
        row.update(
            zip(
                (
                    "parsed_clean",
                    "declaring_files",
                    "formals",
                    "offset_collisions",
                    "logger_calls",
                    "templates",
                    "indexable_templates",
                ),
                map(sum, zip(*extra)),
                strict=True,
            )
        )
        masks = {
            "receiver": own,
            "typed_unique": one,
            "typed_body": body,
            "typed_many": many,
            "weak_unique": fb1,
            "weak_body": fb1 & (weakbodies == 1),
            "weak_many": fb2,
            "resolved": ok,
            "skipped": denied,
            "no_declaration": absent,
            "weak_blocked": rejected,
            "typed_cap": cap,
            "weak_cap": loosecap,
        }
        row.update(
            decls=int(defs.sum()),
            bodies=int(bodies.sum()),
            calls=int(count.sum()),
            arguments=int(args.sum()),
        )
        row.update((k, number(v)) for k, v in masks.items())
        row.update((k + "_args", number(v, args)) for k, v in masks.items())
        row.update(
            incoming_decls=int(np.dot(raw, own & (count <= 12))),
            incoming_cap_decls=int(np.dot(raw, own & (count > 12))),
            typed_edges=int(np.dot(count * ds, strong)),
            weak_edges=number(fb1) + 2 * number(fb2),
            incoming_edges=int(np.dot(count * ds, count <= 12)),
            incoming_unique=int(np.dot(count, own & (count <= 12) & (ds == 1))),
        )
        yield row


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True, parents=True)

    for repo, rows in cohort().items():
        if len(sys.argv) > 1 and repo not in sys.argv[1:]:
            continue
        start = time.monotonic()
        write(WORK / (repo + "_inventory.csv"), aggregate(rows))
        import resource

        print(
            repo,
            "elapsed",
            round(time.monotonic() - start, 1),
            "peak KiB",
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            flush=True,
        )
