"""Audit the index against public refs, Git blobs and published aggregates."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess as sp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WEB = "https://github.com/moleus/cpg_rca"
BASE = "f8bb418fc3eeb514f4b1dfc1fdce8040470fe3e8"
index = json.loads((HERE / "manifest.json").read_bytes())
records = {row["id"]: row for row in index["records"]}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def git(*args):
    return sp.check_output(["git", *args], cwd=ROOT)


def read(row, name):
    key = f"{row['commit']}:{row['directory']}/{name}"
    data = git("cat-file", "blob", key)
    require(hashlib.sha256(data).hexdigest() == row["sha256"][name], key)
    return data


def refs():
    lines = git("ls-remote", "--heads", WEB + ".git", "research/rca-2026-12-31-*")
    return {branch.removeprefix("refs/heads/"): sha
            for sha, branch in (line.split() for line in lines.decode().splitlines())}


def verify_sources(heads):
    urls = {WEB + "/commit/" + sha for sha in [BASE, *index["source_commits"].values()]}
    blobs = {}
    require(index["repository"] == WEB and index["base"] == BASE, "source")
    require(len(index["records"]) == len(records) == 37, "inventory")
    for sha in [BASE, *index["source_commits"].values()]:
        require(git("cat-file", "-t", sha) == b"commit\n", sha)
    if heads is not None:
        require(heads["research/rca-2026-12-31-v-unbiased-upstream"] ==
                index["source_commits"]["V"], "AM dependency V")
    for key, row in records.items():
        branch = row["branch"]
        sha = row["commit"]
        require(re.fullmatch("[0-9a-f]{40}", sha), key)
        require(branch.startswith("research/rca-2026-12-31-" + key.lower() + "-"), key)
        require(git("cat-file", "-t", sha) == b"commit\n", sha)
        if heads is not None:
            require(heads.get(branch) == sha, f"missing or moved: {branch}, expected {sha}")
        prefix = WEB + "/blob/" + sha + "/" + row["directory"] + "/"
        require(row["branch_url"] == WEB + "/tree/" + branch and
                row["commit_url"] == WEB + "/commit/" + sha and
                row["readme_url"] == prefix + "README.md", key)
        urls.update([row["branch_url"], row["commit_url"]])
        require(set(row["artifacts"]) <= row["sha256"].keys(), key)
        require(set(row["related"]) <= records.keys() | index["source_commits"].keys(), key)
        files = blobs[key] = {}
        for file in row["sha256"]:
            files[file] = read(row, file)
            urls.add(prefix + file)
        if "SHA256SUMS" in files:
            for line in files["SHA256SUMS"].decode().splitlines():
                digest, filename = line.split(maxsplit=1)
                require(row["sha256"][filename.removeprefix("./")] == digest, key + filename)
        if row.get("instructions_line"):
            n = row["instructions_line"]
            require(files["README.md"].decode().splitlines()[n-1].startswith("## "), key)
            urls.add(row["readme_url"] + f"?plain=1#L{n}")
    old = json.loads(blobs["AE"]["manifest.json"])["records"]
    require(len(old) == 22, "AE count")
    for earlier in old:
        row = records[earlier["id"]]
        require(all(earlier[field] == row[field] for field in ("commit", "readme_url")) and
                earlier["readme_sha256"] == row["sha256"]["README.md"] and
                list(earlier["artifacts"]) == row["artifacts"], row["id"])
    found = set()
    for doc in HERE.glob("*.md"):
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
            if link.startswith("https://"):
                require(link in urls, link)
                found.add(link)
            else:
                require((HERE/link.split("#")[0]).is_file(), link)
    for row in records.values():
        require({row["branch_url"], row["commit_url"]} <= found, row["id"])
        require(any(link.split("?")[0] == row["readme_url"] for link in found), row["id"])
        require(all(row["readme_url"].removesuffix("README.md")+f in found
                    for f in row["artifacts"]), row["id"])
    print(f"{len(records)} records, {sum(map(len, blobs.values()))} file hashes, "
          f"{len(found)} distinct source links, live refs={heads is not None}")
    return blobs


def check_counts(blobs):
    def data(key, file="results.json"):
        return json.loads(blobs[key][file])

    def csv_rows(key, file):
        return csv.DictReader(blobs[key][file].decode().splitlines())

    parcel = data("AC", "results/parcel.json")["variants"]
    require([parcel[k]["totals"]["roots"] for k in ("base", "t", "ac")] == [14, 9, 14]
            and parcel["ac"]["coverage"]["pooled_lost_callee"] == 2, "AC")
    checks = blobs["AC"]["results/checks.txt"].decode().splitlines()
    require("base matched 6 observed 15 returned 8 sites 12" in checks and
            "ac matched 12 observed 15 returned 12 sites 12" in checks, "AC observations")
    census = data("AD", "results/metrics.json")["census"]
    require((census["sites"], census["internal"]) == (836, 411) and
            [census["policies"][m]["internal_hits"] for m in ("lookup", "direct", "concrete")]
            == [411, 411, 410], "AD")
    require(data("AH", "static.json")["eligible_excerpts"]["direct"] == 1 and
            data("AH", "synthetic.json")["direct"]["eligible"] == 12, "AH")
    grid = data("AJ")["groups"]
    require([grid["grid"]["models"][m]["exact"] for m in ("up", "context")] == [9, 72]
            and grid["recursive"]["models"]["context"]["accepted"] == 16, "AJ")
    ak = data("AK", "results/metrics.json")["variants"]
    require([ak[m]["method_entries"] for m in ("base", "ac", "hybrid")] == [571, 574, 577]
            and ak["hybrid"]["witness"]["hit_executions"] == 2, "AK")
    al = data("AL", "results/summary.json")["inputs"]["commons"]
    wall = [statistics.median(r["wall_sec"] for r in al[m]["trials"]) for m in ("base", "patched")]
    require([round(w, 2) for w in wall] == [398.17, 78.69] and round(wall[0]/wall[1], 2) == 5.06, "AL")
    am = data("AM")["cli"]
    require(len(am) == 6 and all(c["patched"]["observed"] == 20 for c in am.values()), "AM")
    for name, row in am.items():
        require(row["patched"]["own_hits"] == (5 if name.startswith("old") else 20) and
                row["patched"]["joern_hits"] == (7 if name.endswith("478") else 8), name)
    an = data("AN", "results/aj.json")
    require(an["up"]["scale_normal"]["series"][-1]["extra"] == 4032 and
            an["8"]["recursive_normal"]["missing"] == 0 and
            data("AN", "results/summary.json")["java"]["an8"]["site"]["miss"] == 2, "AN")
    control = data("AN", "results/summary.json")["controls"]["parcel"]
    require([control[m][1::2].count("hit") for m in ("ac", "an8", "acan8")] == [0, 0, 2],
            "AN wrapper")
    ao = data("AO")["results"]
    require(sum(ao[k]["ah_direct_projection"]["tp"] for k in ("B", "J")) == 11, "AO")
    for group, expected in [("AO", [11, 15]), ("holdout", [16, 36])]:
        require([data("AS")[group]["scores"][view]["tp"] for view in
                 ("direct", "direct-subset")] == expected, "AS " + group)
    aq = {(r["dataset"], r["mode"]): (int(r["joern_exact"]), int(r["joern_unknown"]))
          for r in csv_rows("AQ", "results/metrics.csv") if r["group"] == "all"}
    for kind, before, after in [("release", (2, 16), (18, 0)), ("fixture", (7, 18), (19, 0))]:
        require(aq[kind, "none"] == aq[kind, "decoy"] == before and aq[kind, "full"] == after, kind)
    ar = {(r["scope"], r["base"], r["other"]): r for r in csv_rows("AR", "pairs.csv")}
    for scope, a, b, values in [
        ("hard", "flat", "full", [3824, 1022, 1085, 196, 133]),
        ("seen", "flat", "turn", [2675, 707, 785, 129, 51]),
        ("seen", "flattext", "fulltext", [2675, 1117, 1158, 121, 80]),
        ("unseen", "flat", "full", [1149, 315, 305, 22, 32]),
    ]:
        r = ar[scope, a, b]
        require([int(r[k]) for k in ("n", "base_hits", "other_hits", "wins", "losses")] == values
                and values[2]-values[1] == values[3]-values[4], "AR " + b)
    at = data("AT", "results/metrics.json")["runtime"]
    require([(r["completed"], len(r["negative_default"]), r["negative_cases"])
             for r in (at["flow"], at["on"])] == [(0, 1, 7), (2, 4, 7)], "AT")
    require(len(at["on"]["negative_strict"]) == 2, "AT strict")
    print("Published aggregates verified. AG uses executable tests in replay.py.")


def fetch():
    require(git("remote", "get-url", "origin").decode().strip() == WEB+".git", "origin")
    pins = [BASE, *index["source_commits"].values(), *(row["commit"] for row in records.values())]
    require(all(re.fullmatch("[a-f0-9]{40}", sha) for sha in pins), "invalid pin")
    git("fetch", "--no-tags", "--filter=blob:none", "origin", *pins)
    # Fetch the small experiment files together, leaving unrelated blobs out.
    wanted = set()
    for row in records.values():
        for line in git("ls-tree", "-r", row["commit"], "--", row["directory"]).decode().splitlines():
            meta, path = line.split("\t")
            if path.removeprefix(row["directory"] + "/") in row["sha256"]:
                wanted.add(meta.split()[-1])
    sp.run(["git", "fetch", "--no-tags", "--no-write-fetch-head", "--filter=blob:none",
            "origin", "--stdin"], cwd=ROOT, check=True, text=True,
           input="".join(sha+"\n" for sha in sorted(wanted)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true", help="fetch pinned inputs from origin")
    parser.add_argument("--live", action="store_true", help="check the public branch tips too")
    args = parser.parse_args()
    if args.fetch:
        fetch()
    check_counts(verify_sources(refs() if args.live else None))
