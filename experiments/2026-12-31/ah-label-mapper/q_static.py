"""Static check only. Parse four pinned reverse-patch excerpts in syntax scaffolds."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen

from java_labels import map_sources
from projection import project

Q = "4397ad99e1c164728deb8ecfb196c275a5873293:experiments/2026-12-31/q-ground-truth/"
AA = "490a8fd5d06afcb60b99b902a7b334e2651c3478:experiments/2026-12-31/aa-label-bounds/"
PINS = {
    Q+"inputs.tsv": "fd38e0ab3b7946d4ca4e13f1fc23e05d377021b6f78b6ee7c77d6f2034275ad9",
    Q+"results/snapshots.json": "f43cd3249df0fbb6ed72c87b99184b3d9ffc46bdb0b9d19b94428aabb3c83f74",
    Q+"results/extended.json": "22f11880fe6eaf0399c1dcc52decf97c6784001b73f4c65498d87e4d4ead579e",
    AA+"bounds.csv": "d22afdab7263bede56a4c1143c8705047fb7be2a726d632350bfb13ec3448ded",
}
PATCHES = {"Compress15": "Compress15.src.patch", "Compress30": "Compress30.src.patch",
           "G7": "gold-G7.src.patch", "G9": "gold-G9.src.patch"}


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def verified(data, sha):
    require(hashlib.sha256(data).hexdigest() == sha, f"Hash mismatch, expected {sha}")
    return data.decode("utf8")


def published(spec):
    return verified(subprocess.check_output(["git", "show", spec]), PINS[spec])


def inputs(cache, fetch):
    manifest = {r["key"]: r for r in csv.DictReader(io.StringIO(published(Q+"inputs.tsv")), delimiter="\t")}
    if fetch:
        cache.mkdir(exist_ok=True, parents=True)
    for case, key in PATCHES.items():
        row, file = manifest[key], cache / key
        if not file.exists() and fetch:
            url = row["source"]
            require(url.startswith("https://raw.githubusercontent.com/rjust/defects4j/")
                    and url.endswith(".src.patch"), key)
            with urlopen(url, timeout=20) as response:
                data = response.read(4096)
            verified(data, row["sha256"])
            file.write_bytes(data)
        yield case, verified(file.read_bytes(), row["sha256"])


def fragments(patch, before):
    # Defects4J patches go fixed -> buggy. '+' belongs to the before snapshot.
    result = {}
    for chunk in patch.split("diff --git ")[1:]:
        path = chunk.split()[0][2:]
        out = []
        for hunk in chunk.split("\n@@ ")[1:]:
            header, *lines = hunk.splitlines()
            counts = re.match(r"-\d+,(\d+) \+\d+,(\d+) @@", header)
            keep = [line[1:] for line in lines if line.startswith((" ", "+" if before else "-"))]
            require(len(keep) == int(counts[2 if before else 1]), path)
            out.append(keep)
        result[path] = out
    return result


def wrap(name, hunks):
    # These four pinned inputs have known cut points. Keep every changed line.
    h = hunks[0]
    if name == "ZipArchiveEntry":
        body = ["boolean equals(Object other) {", *h, "; }"]
    elif name == "BZip2CompressorInputStream":
        body = ["int read(byte[] b, int offs, int len) {", *h, "}"]
    elif name == "JsonReader":
        body = []
        for signature, part in zip(("long nextLong()", "int nextInt()"), hunks, strict=True):
            body.extend([signature + " {", *part, "} finally {} } }"])
    elif name == "TypeAdapters":
        body = ["Object x = new Base(){", *h[1:]]
    elif name == "JsonTreeWriter":
        # The next double overload's declaration is in the context. Close its body.
        body = [*h[2:-1], "}"]
    elif name == "JsonWriter":
        # No peer declaration visible in this hunk, so only insertion is observable.
        body = h[3:-3]
    else:
        raise ValueError(name)
    return "\n".join(["class " + name + " {", *body, "}"])


def run_case(patch, snapshot):
    def tree(before):
        parts = fragments(patch, before)
        require(parts.keys() == snapshot["files"].keys(), "Different file set from Q")
        return {p: wrap(Path(p).stem, hunks) for p, hunks in parts.items()}

    result = map_sources(tree(True), tree(False))
    require(not result["errors"], result["errors"])
    # Cross-check touched owners against Q's javac metadata. Fragment positions differ.
    edits = [e for f in snapshot["files"].values() for e in f["edits"]]
    expected = {ref.split("@")[0] for edit in edits for ref in edit["old"] if "$anon" not in ref}
    actual = {ref.split("|")[1].split("@")[0].replace("java.lang.", "")
              for refs in result["candidates"].values() for ref in refs}
    require(expected == actual, "Different old owners")
    additions = {ref.split("@")[0] for edit in edits if not edit["old"] for ref in edit["new"]}
    post = {ref.split("|")[1].split("@")[0].replace("java.lang.", "")
            for kind in ("inserted", "overload") for ref in result["unmatched"][kind]}
    require(post == additions, "Different post-only owners")
    return result


def audit(cache, fetch=False):
    snaps = json.loads(published(Q+"results/snapshots.json"))
    trials = json.loads(published(Q+"results/extended.json"))
    bounds = csv.DictReader(io.StringIO(published(AA+"bounds.csv")))
    rows = {r["scenario"]: [int(r["delta_min"]), int(r["delta_max"])] for r in bounds
            if (r["sample"], r["rule"], r["k"], r["n"]) == ("B", "any", "50", "41")
            and r["scenario"] in ("proxy", "c30", "both")}
    require(rows == {"proxy": [2, 2], "c30": [0, 2], "both": [-2, 2]}, rows)
    cases = {key: run_case(patch, snaps[key]) for key, patch in inputs(cache, fetch)}
    summary = {}
    for key, r in cases.items():
        summary[key] = dict(state=r["state"], direct=len(r["candidates"]["direct"]),
                            insertion_only=len(r["candidates"]["insertion_only"]),
                            unmatched={k: len(v) for k, v in r["unmatched"].items()},
                            Q_line_direct=snaps[key]["direct"], Q_gap_only=snaps[key]["gap_only"])
    require(cases["Compress15"]["state"] == "direct", "Mixed change lost")
    require(cases["Compress30"]["state"] == "needs_gap_review", "Gap promoted")
    require(cases["G7"]["state"] == "needs_gap_review", "G7 token sensitivity")
    require(cases["G9"]["state"] == "unknown", "Implicit adapter transfer")
    require(any("local_or_anonymous" in item["reasons"]
                for item in cases["G9"]["unmatched"]["ambiguous"]), "Missing adapter")
    # Use Q's existing experimental conclusions separately from structural labels.
    # This is a declared contract-to-edit-group crosswalk, not new causal evidence.
    groups = {"Compress15": {"N": "ZipArchiveEntry#equals", "C": "ZipArchiveEntry#equals"},
              "G7": {"L": "JsonReader#nextLong", "I": "JsonReader#nextInt"},
              "G9": {"W": "JsonWriter#value", "T": "JsonTreeWriter#value"}}
    contracts = {"Compress15": ["empty different equal"], "G7": ["long int"],
                 "G9": ["stream tree adapter_stream adapter_tree",
                        "stream tree adapter_stream adapter_tree stream_true tree_true adapter_stream_true adapter_tree_true"]}
    for key, criteria in contracts.items():
        mapping = cases[key]
        side = "after" if key == "G9" else "before"
        targets = {d["owner"]+"#"+d["name"]: side+":"+d["id"] for d in mapping["declarations"][side]
                   if side == "before" or d["id"] in
                   mapping["unmatched"]["inserted"] + mapping["unmatched"]["overload"]}
        evidence = []
        for contract in criteria:
            minima = trials[key]["minima_executable"][contract]
            sets = [sorted({targets[groups[key][g]] for g in m}) for m in minima]
            review = dict(source=Q+"results/extended.json", contract=contract, minima=sets,
                          snapshot=mapping["snapshot"])
            status, old_sets = project(mapping, review=review)
            evidence.append(dict(Q_minima=minima, status=status, feasible_sizes=[len(s) for s in old_sets]))
        summary[key]["Q_contracts"] = evidence
    require([e["Q_minima"] for e in summary["G9"]["Q_contracts"]] == [["W"], ["WT"]], "G9 minima")
    require(all(e["status"] == "outside_old_pool" for e in summary["G9"]["Q_contracts"]), "G9 scope")
    # Aggregate metadata only. Seven cases, not seven independently parsed sources.
    require(all(v["old_targets"] == v["direct"] + v["gap_only"] for v in snaps.values()),
            "Q line target accounting")
    metadata = {}
    for name, keep in [("all", lambda v: True),
                       ("no_gap_only_target", lambda v: not v["gap_only"]),
                       ("no_gap_at_all", lambda v: not v["gap_only"] and not v["both"])]:
        cohort = [v for v in snaps.values() if keep(v)]
        metadata[name] = dict(cases=len(cohort), old_targets=sum(v["old_targets"] for v in cohort))
    return {"static_excerpts": summary, "AA_B_any50_delta_counts_n41": rows,
            "Q_line_metadata_only": metadata,
            "eligible_excerpts": {p: sum(bool(project(r, p)[1]) for r in cases.values())
                                  for p in ("direct", "anchored", "partial")}}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("cache", type=Path)
    cli.add_argument("--fetch", action="store_true", help="Download only the four missing source patches")
    args = cli.parse_args()
    print(json.dumps(audit(args.cache, args.fetch), indent=2, sort_keys=True))
