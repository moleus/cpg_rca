"""Case-level paired comparison on the same pre-patch tree, with fixed BM25."""

import csv, hashlib, os, json, re, subprocess, sys, tempfile, zlib
from collections import defaultdict
from pathlib import Path
from meta import CACHE, HERE, LAB, read, save, sample
from acquire import extract, build


def norm(line):
    # Ignore only whitespace and prefixes before the first recognized level.
    return " ".join(line[build.LEVEL.search(line[:180]).start() :].split())


def read_inputs():
    groups = defaultdict(list)
    for r in read(HERE / "sources.csv"):
        groups[r["issue"]].append(r)
    new = Path(os.environ.get("RCA_NEW", "/tmp/fresh"))
    desc = {
        **json.loads((new / "work/logs.json").read_bytes()),
        **json.loads(
            (Path(os.environ.get("RCA_DEEP", "/tmp/deep")) / "logs.json").read_bytes()
        ),
    }
    items = {}
    texts = {}
    snapshots = sample()
    for k, files in groups.items():
        msgs = []
        early = []
        aslog = []
        context = {2: [], 10: []}
        from_report = desc[k]
        seen = {norm(x) for x in from_report}
        for r in files:
            raw = (CACHE / r["id"]).read_bytes()
            assert hashlib.sha256(raw).hexdigest() == r["sha256"]
            lines = extract(raw)
            assert lines and len(lines) == int(r["lines"])
            msgs.extend(lines)
            for radius, window in context.items():
                neighbors = set()
                for j, x in enumerate(lines):
                    if norm(x) in seen:
                        neighbors.update(
                            range(max(j - radius, 0), min(j + radius + 1, len(lines)))
                        )
                window.extend(lines[j] for j in sorted(neighbors))
            if r["ext"] == ".log":
                aslog.extend(lines)
            if 0 <= float(r["from_open_minutes"]) <= 1440:
                early.extend(lines)
        other = {norm(x) for x in msgs}
        combined = [*from_report, *msgs]
        logs = [*from_report, *aslog]
        items[k] = dict(
            issue=k,
            repo=snapshots[k]["repo"],
            split=snapshots[k]["split"],
            attached=len(files),
            base_lines=len(from_report),
            extracted=len(msgs),
            log_lines=len(aslog),
            early_lines=len(early),
            distinct_base=len(seen),
            distinct_file=len(other),
            shared=len(seen & other),
            additional=len(other - seen),
            only_report=len(seen - other),
        )
        texts[k] = dict(
            original=from_report,
            combined=combined,
            attached_only=msgs,
            strict_ext=logs,
            within_day=[*from_report, *early],
            near2=[*from_report, *context[2]],
            near10=[*from_report, *context[10]],
        )
    return items, texts


def rank(items, texts):
    cohorts = defaultdict(list)
    for k, r in items.items():
        cohorts[r["repo"]].append(k)
    cases = {
        r["issue"]: r
        for p in (LAB / "apache", LAB / "deep/fresh")
        for r in read(p / "cases.csv")
    }
    known = {
        r["issue"]: r
        for p in ["files_dev.csv", "files_test.csv", "fresh/files_fresh.csv"]
        for r in read(LAB / "deep" / p)
    }
    binary = CACHE / "lex"
    subprocess.run(
        ["g++", "-O3", "-std=c++17", str(LAB / "deep/lex.cpp"), "-o", str(binary)],
        check=True,
    )
    for repo, keys in sorted(cohorts.items()):
        root = Path(
            "/tmp/apache"
            if repo in ("hive", "hadoop")
            else "/tmp/validation"
            if repo in ("hbase", "cassandra")
            else os.environ.get("RCA_NEW", "/tmp/fresh")
        )
        gold = {}
        with tempfile.TemporaryDirectory(dir=CACHE) as d:
            folder = Path(d)
            blobs = set()
            with (
                (folder / "snapshots.tsv").open("w") as stream,
                (folder / "queries.tsv").open("w") as q,
            ):
                print("issue", *texts[keys[0]], sep="\t", file=q)
                for k in keys:
                    r = cases[k]
                    raw = (
                        zlib.decompress((root / "trees" / r["parent"]).read_bytes())
                        .decode()
                        .splitlines()
                    )
                    print("@" + k, file=stream)
                    print(*raw, sep="\n", file=stream)
                    targets = set(json.loads(r["paths"]))
                    gold[k] = set()
                    for i, line in enumerate(raw):
                        b, p = line.split("\t", 1)
                        blobs.add(b)
                        if p in targets:
                            gold[k].add(i)
                    assert len(gold[k]) == len(targets)
                    print(
                        k,
                        *(
                            " ".join(re.findall("[a-zA-Z]{2,80}", " ".join(v)))
                            for v in texts[k].values()
                        ),
                        sep="\t",
                        file=q,
                    )
            with (folder / "sources.raw").open("wb") as stream:
                subprocess.run(
                    ["git", "-C", str(root / repo), "cat-file", "--batch"],
                    input=("\n".join(sorted(blobs)) + "\n").encode(),
                    stdout=stream,
                    check=True,
                )
            out = folder / "ranks.tsv"
            subprocess.run(
                [str(binary), d, str(folder / "queries.tsv"), str(out)], check=True
            )
            with out.open() as f:
                for r in csv.DictReader(f, delimiter="\t"):
                    k = r.pop("issue")
                    for tag, v in r.items():
                        scores = {
                            int(x): int(y)
                            for x, y in (s.split(":") for s in v.split(",") if s)
                        }
                        items[k][tag] = min(
                            (scores[x] for x in gold[k] if scores.get(x)), default=0
                        )
                    assert int(known[k]["bm25"]) == items[k]["original"], k
        print(repo, len(keys), file=sys.stderr)
    save("ranks.csv", list(items.values()))


def report():
    inv = read(HERE / "inventory.csv")
    rows = read(HERE / "ranks.csv")
    assert len(rows) == len(set(r["issue"] for r in inv if int(r["matched"])))
    for title, part in [
        ("all", inv),
        ("transfer", [r for r in inv if r["split"] != "dev"]),
    ]:
        print(
            title,
            "tickets",
            len(part),
            [
                (f, sum(int(r[f]) > 0 for r in part), sum(int(r[f]) for r in part))
                for f in "attached text early size_ok downloaded unreadable plain matched".split()
            ],
        )
    from statistics import median

    for name, p in [
        ("all", rows),
        ("transfer", [r for r in rows if r["split"] != "dev"]),
        ("log_only", [r for r in rows if int(r["log_lines"])]),
        (
            "transfer_shared",
            [r for r in rows if int(r["shared"]) and r["split"] != "dev"],
        ),
        ("shared", [r for r in rows if int(r["shared"])]),
        ("same_day", [r for r in rows if int(r["early_lines"])]),
    ]:
        if not p:
            continue
        print(
            name,
            len(p),
            "median lines description, attachment",
            median(int(r["base_lines"]) for r in p),
            median(int(r["extracted"]) for r in p),
        )
        print(
            "any overlap, any new, attachment longer",
            sum(int(r["shared"]) > 0 for r in p),
            sum(int(r["additional"]) > 0 for r in p),
            sum(int(r["extracted"]) > int(r["base_lines"]) for r in p),
        )
        for field in [
            "original",
            "attached_only",
            "combined",
            "within_day",
            "strict_ext",
            "near2",
            "near10",
        ]:

            def hit(r, t):
                return 0 < int(r[t]) <= 10

            print(
                field,
                sum(hit(r, field) for r in p),
                sum(hit(r, field) and not hit(r, "original") for r in p),
                sum(hit(r, "original") and not hit(r, field) for r in p),
            )


if __name__ == "__main__":
    if "--run" in sys.argv:
        rank(*read_inputs())
    report()
