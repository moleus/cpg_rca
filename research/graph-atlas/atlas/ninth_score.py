"""Join the full-graph projections to frozen inputs. Missing builds count as misses."""

import csv
import gzip
import hashlib
import io
import json
import subprocess
import sys
from .ninth import dest, expected, pairs, wave, write_csv
from .report import by_key
from .ninth_graph import observations
from .target_paths import LEGACY
from worker import modes

variants = ("initialized", "distance", "stored", "supplied", "constant", "combined")
checks = (
    "deep_values",
    "deep_receiver",
    "deep_bothcall",
    "raw_exact",
    "raw_methods",
    "prod_walk",
)


def hit(r):
    return int(1 <= int(r) <= 10)


def read_inputs(k, row):
    folder = dest / "prior"
    with gzip.open(folder / (k + "-features.tsv.gz"), "rt") as f:
        scores = {}
        for r in csv.DictReader(f, delimiter="\t"):
            assert r["issue"] == k and r["scope"] == "all" and r["method"] not in scores
            scores[r["method"]] = float(r["initialized"])
    with gzip.open(folder / (k + "-targets.tsv.gz"), "rt") as f:
        gold = set()
        for r in csv.DictReader(f, delimiter="\t"):
            assert r["issue"] == k and r["method"] not in gold
            gold.add(r["method"])
    assert len(scores) == int(row["pool"]) and len(gold) == int(row["gold"])
    assert len(gold.intersection(scores)) == int(row["retrieved"])
    return scores, gold


def details(path, stats, base, gold):
    names, files, extra, declared = {}, set(), {}, {}
    repeats = set()
    digest = None
    cols = None
    with gzip.open(path, "rt") as f:
        for line in f:
            if line.startswith(("P\t", "X\t")):
                continue
            tag, *x = line.rstrip("\n").split("\t")
            if tag == "F":
                assert x[0] not in files
                files.add(x[0])
            elif tag == "R":
                key = x[1]
                if key in names:
                    repeats.add(key)
                names[key] = (x[0], int(x[3]), *map(int, x[9::2]))
                assert len(names[key]) == len(modes) + 2
            elif tag == "Z":
                if x[0] == "0":
                    cols = x[1:]
                else:
                    assert cols and x[0] not in extra
                    extra[x[0]] = dict(zip(cols, map(int, x[1:]), strict=True))
            elif tag == "S":
                declared[x[0]] = int(x[1])
            elif tag == "D":
                digest = x[0]
    assert cols and set(checks) <= set(cols) and digest == stats["digest"]
    assert declared.items() <= stats.items() and len(files) == stats["parsed"]
    found = (gold & names.keys()) - repeats
    out = dict(
        target_file=sum(m.rsplit(":", 1)[0] in files for m in gold),
        declared_targets=len(found),
        target_expr=sum(names[m][1] > 0 for m in found),
        ambiguous_targets=len(gold & repeats),
    )
    for j, mode in enumerate(modes):
        out[mode + "_targets"] = sum(names[m][j + 2] > 0 for m in found)
    for mode in checks:
        out[mode + "_targets"] = sum(
            extra.get(names[m][0], {}).get(mode, -1) > 0 for m in found
        )
    assert out["deep_values_targets"] >= out["values_targets"]
    assert out["deep_receiver_targets"] >= out["receiver_targets"]
    assert out["deep_bothcall_targets"] >= out["bothcall_targets"]
    active = {
        m: b
        for m, b in base.items()
        if m in names and m not in repeats and names[m][3] > 0
    }
    best = max((v for m, v in active.items() if m in gold), default=None)
    out.update(
        hard_pool=len(active),
        hard_targets=len(gold.intersection(active)),
        hard=sum(v >= best for v in active.values()) if best is not None else 0,
    )
    return out


def evaluate(mode, k, row, census):
    folder = dest / ("graphs-" + mode)
    info = folder / (k + ".all.json")
    path = folder / (k + ".all.tsv.gz")
    base, gold = read_inputs(k, row)
    if not (info.is_file() and path.is_file()):
        return {"built": 0, **{v: 0 for v in variants}, "hard": 0}
    stats = json.loads(info.read_bytes())
    assert stats["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert (
        stats["issue"] == k
        and stats["parent"] == pairs[k]["parent"] == census["parent"]
    )
    assert stats["repo"] == row["repo"] == census["repo"]
    assert (
        stats["roots_sha256"]
        == hashlib.sha256(
            json.dumps(observations(k, mode), sort_keys=True).encode()
        ).hexdigest()
    )
    assert (
        stats["manifest"] == census["java_manifest_sha256"]
        and stats["tree"] == census["tree"]
    )
    assert stats["parsed"] == int(census["regular_java"])
    result = subprocess.check_output(
        [
            "perl",
            "atlas/project_rank.pl",
            folder,
            dest / "prior" / k,
            k,
            "-",
            "--intake",
        ],
        text=True,
    )
    (rank,) = csv.DictReader(io.StringIO(result))
    assert rank.pop("issue") == k and rank.pop("digest") == stats["digest"]
    rank = {key: int(v) for key, v in rank.items()}
    assert rank.pop("methods") == stats["methods"] and rank.pop("gold") == len(gold)
    assert (
        rank["prior"] == len(base)
        and rank["pool"] == stats["methods"] + rank["unmatched"]
    )
    audit = details(path, stats, base, gold)
    fields = (
        "digest",
        "version",
        "manifest",
        "parsed",
        "syntax",
        "diagnostics",
        "boundMethods",
        "nodes",
        "edges",
        "decl_local",
        "decl_parameter",
        "decl_static",
        "decl_instance",
        "boundAccess",
        "unboundAccess",
        "sourceInvocations",
        "siteSource",
        "siteOther",
        "siteUncertain",
        "unvisitedSites",
        "anchors",
        "logMethods",
        "logs",
        "stack",
        "frameMethods",
        "frameCalls",
        "lines",
        "extra_unique",
        "extra_ambiguous",
    )
    if wave not in LEGACY:
        from .coverage_replay import counts

        fields += ("logInfoCalls", "logOwners", "logWithoutCall")
        fields += tuple(counts)
    return dict(
        built=1,
        declarations=stats["methods"],
        **{f: stats.get(f, 0) for f in fields},
        **audit,
        **rank,
    )


def summary(rows):
    groups = {
        "intake": rows,
        "clean": [r for r in rows if int(r["clean"])],
        "primary": [r for r in rows if int(r["primary"])],
        "unique": [r for r in rows if int(r["unique"])],
        "outside": [r for r in rows if int(r["primary"]) and int(r["outside"])],
    }
    for p in sorted({r["repo"] for r in rows}):
        groups[p] = [r for r in groups["primary"] if r["repo"] == p]
    for label, group in groups.items():
        for variant in (*variants, "hard"):
            pairs_hit = [(hit(r["initialized"]), hit(r[variant])) for r in group]
            yield dict(
                group=label,
                variant=variant,
                reports=len(group),
                built=sum(r["built"] for r in group),
                hits=sum(b for _, b in pairs_hit),
                gains=pairs_hit.count((0, 1)),
                losses=pairs_hit.count((1, 0)),
                need=(4 * len(group) + 4) // 5,
            )


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    mode = sys.argv[2]
    assert mode in ("prior", "all")
    census = by_key(wave + "-census")
    with (dest / "eligibility.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(pairs) == expected
    assert {r["issue"] for r in rows} == pairs.keys()
    for r in rows:
        k = r["issue"]
        r["old_rank"] = r.pop("initialized")
        r["old_pool"] = r.pop("pool")
        r.update(evaluate(mode, k, r | {"pool": r["old_pool"]}, census[k]))
    columns = list(dict.fromkeys(f for r in rows for f in r))
    write_csv(
        dest / (mode + "-audit.csv"), [{k: r.get(k, "") for k in columns} for r in rows]
    )
    write_csv(dest / (mode + "-summary.csv"), list(summary(rows)))
    if not all(r["built"] for r in rows):
        raise RuntimeError("Partial builds retained in denominator")


if __name__ == "__main__":
    main()
