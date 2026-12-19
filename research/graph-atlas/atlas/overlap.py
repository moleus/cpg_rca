import re, subprocess, hashlib
from collections import defaultdict, Counter
from .fresh import cache, build, configure, original, dataset
from .data import queries, root
from .sets import additional, later, fourth, fifth
from .report import read, save


def blobs(p, r):
    raw = subprocess.check_output(
        [
            "git",
            "-C",
            str(root / (p + ".git")),
            "diff",
            "--raw",
            "--no-abbrev",
            "--no-renames",
            "--diff-filter=M",
            r["parent"],
            r["fix"],
        ],
        text=True,
    )
    for line in raw.splitlines():
        details, path = line.split("\t", 1)
        if build.prod(path):
            yield details.split()[2]


def main():
    configure()
    fields = queries()
    fields.update(build.reports(cache))
    seen = defaultdict(lambda: defaultdict(set))
    pairs = [(p, r) for p in ("kafka", "flink", "zookeeper") for r in read(p)] + [
        (r["repo"], r) for r in read("external-pairs")
    ]
    if dataset in ("reserve", "next", "fourth", "fifth", "sixth"):
        build.PROJECTS = {k: p for k, (p, sha) in original.items()}
        fields.update(build.reports(root / "fresh"))
        pairs.extend((r["repo"], r) for r in read("reserve-pairs"))
    if dataset in ("next", "fourth", "fifth", "sixth"):
        build.PROJECTS = {k: p for k, (p, sha) in additional.items()}
        fields.update(build.reports(root / "reserve"))
        pairs.extend((r["repo"], r) for r in read("next-pairs"))
    if dataset in ("fourth", "fifth", "sixth"):
        build.PROJECTS = {k: p for k, (p, sha) in later.items()}
        fields.update(build.reports(root / "next"))
        pairs.extend((r["repo"], r) for r in read("fourth-pairs"))
    if dataset in ("fifth", "sixth"):
        build.PROJECTS = {k: p for k, (p, sha) in fourth.items()}
        fields.update(build.reports(root / "fourth"))
        pairs.extend((r["repo"], r) for r in read("fifth-pairs"))
    if dataset == "sixth":
        build.PROJECTS = {k: p for k, (p, sha) in fifth.items()}
        fields.update(build.reports(root / "fifth"))
        pairs.extend((r["repo"], r) for r in read("sixth-pairs"))
    out = []
    for p, r in pairs:
        k = r["issue"]
        f = fields[k]
        if "fields_sha256" in r:
            assert r["fields_sha256"] == build.digest(f)
        logs = "\n".join(build.lines(f["description"] or ""))
        assert logs
        norm = " ".join(re.findall("[a-z]{3,}", logs.lower()))
        hashes = sorted(set(blobs(p, r)))
        assert hashes
        item = dict(issue=k, repo=p, blobs=len(hashes))
        for name, values in [("raw", [logs]), ("words", [norm]), ("source", hashes)]:
            keys = [hashlib.sha256(v.encode()).digest() for v in values if v]
            for key in keys:
                seen[name][key].add((p, k))
            item[name] = keys
        out.append(item)
    for item in out:
        for name in seen:
            peers = {
                (p, k)
                for key in item[name]
                for p, k in seen[name][key]
                if p != item["repo"]
            }
            item[name] = " ".join(sorted(k for _, k in peers))
    save(dataset + "-overlap", out)
    print(len(out), Counter((r["repo"], name) for r in out for name in seen if r[name]))


if __name__ == "__main__":
    main()
