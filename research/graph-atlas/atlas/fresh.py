import re, json, subprocess, sys
from .sets import additional, collection, later, fourth, fifth, sixth
from collections import defaultdict, Counter
from datetime import datetime
from .data import root, rows
from .archive import write
from importlib.util import module_from_spec, spec_from_file_location
from .data import source

spec = spec_from_file_location("atlas_apache_build", source / "build.py")
build = module_from_spec(spec)
spec.loader.exec_module(build)

projects = {
    "AMQ": ("activemq", "1b26966887c8f2dfe393ad349434fc20f0ce99f5"),
    "ARTEMIS": ("activemq-artemis", "433f8731508c1ea1de14a8d28ea4300e7d05899d"),
    "STORM": ("storm", "04639f4c0b0dd2c88415f32e0c518f49a6616022"),
    "ACCUMULO": ("accumulo", "b7c826ee4d2aefba3bb17920e1544e8309a79071"),
    "HDDS": ("ozone", "ce7edefba028ebbdfb31b2b30501cc9e0fd612b0"),
}
original = projects
dataset = collection(sys.argv[2] if len(sys.argv) > 2 else "")
if dataset == "reserve":
    projects = additional
if dataset == "next":
    projects = later
if dataset == "fourth":
    projects = fourth
if dataset == "fifth":
    projects = fifth
if dataset == "sixth":
    projects = sixth
cache = root / ("fresh" if dataset == "external" else dataset)


def configure():
    build.PROJECTS = {k: v[0] for k, v in projects.items()}
    build.HEADS = dict(projects.values())
    build.KEY = re.compile(r"(?<![A-Z0-9])(" + "|".join(projects) + r")-(\d+)\b", re.I)


def main():
    configure()
    excluded = set()
    for p in ["lab/targets.json", "log-order/gold.json"]:
        data = json.loads((root / p).read_text())
        if dataset in ("next", "fourth", "fifth", "sixth"):
            assert set(projects).isdisjoint(k.split("-")[0] for k in data)
        excluded.update(data)
        excluded.update(v["fix"] for v in data.values())
    for p in ["graph-atlas/catalog.json", "log-order/records.json"]:
        excluded.update(v["base"] for v in json.loads((root / p).read_text()).values())
    for r in rows(root / "research/rca-evidence/apache/cases.csv"):
        excluded.update([r["issue"], r["fix"], r["parent"]])
    if dataset in ("next", "reserve", "fourth", "fifth", "sixth"):
        for path in [
            root / "research/rca-evidence/deep/fresh/cases.csv",
            "results/external-pairs.csv",
        ]:
            for r in rows(path):
                excluded.update([r["issue"], r["fix"], r["parent"]])
        if dataset in ("next", "fourth", "fifth", "sixth"):
            for r in rows("results/reserve-pairs.csv"):
                excluded.update([r["issue"], r["fix"], r["parent"]])
        if dataset in ("fourth", "fifth", "sixth"):
            for r in rows("results/next-pairs.csv"):
                excluded.update([r["issue"], r["fix"], r["parent"]])
        if dataset in ("fifth", "sixth"):
            for r in rows("results/fourth-pairs.csv"):
                excluded.update([r["issue"], r["fix"], r["parent"]])
        if dataset == "sixth":
            for r in rows("results/fifth-pairs.csv"):
                excluded.update([r["issue"], r["fix"], r["parent"]])
        for r in rows(root / "research/rca-evidence/deep/sample.csv"):
            excluded.update([r["key"], r["parent"]])
    links = defaultdict(list)
    for repo, sha in projects.values():
        clone = cache / (repo + ".git")
        if not (cache / repo).exists():
            (cache / repo).symlink_to(clone.resolve(), target_is_directory=True)
        subprocess.run(
            ["git", "-C", str(clone), "cat-file", "-e", sha + "^{commit}"], check=True
        )
        for record in build.history(cache, repo):
            links[record["key"]].append(record)
    inventory = []
    pairs = []
    for k, f in build.reports(cache):
        desc = f["description"] or ""
        created = datetime.fromisoformat(f["created"])
        assert created.utcoffset() is not None
        found = links[k]
        strict = (
            len(found) == 1
            and bool(found[0]["modified"])
            and found[0]["time"] >= created.timestamp()
        )
        n = sum(1 for _ in build.lines(desc))
        item = dict(
            issue=k,
            repo=build.PROJECTS[k.split("-")[0]],
            fields_sha256=build.digest(f),
            links=len(found),
            strict=int(strict),
            logs=n,
        )
        inventory.append(item)
        if not strict or not n:
            continue
        r = found[0]
        assert not {k, r["parent"], r["fix"]} & excluded, k
        pairs.append(
            dict(**item, parent=r["parent"], fix=r["fix"], files=len(r["modified"]))
        )
    assert len({r["issue"] for r in inventory}) == len(inventory)
    assert len({r["fix"] for r in pairs}) == len(pairs)
    write(dataset + "-inventory", inventory)
    write(dataset + "-pairs", pairs)
    print(
        len(inventory),
        sum(r["strict"] for r in inventory),
        len(pairs),
        Counter(r["repo"] for r in pairs),
    )


if __name__ == "__main__":
    main()
