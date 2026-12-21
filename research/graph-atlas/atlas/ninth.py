"""Replay the archived prior on a new set of Apache repositories in a cloud workspace."""

import csv
import gzip
import json
import os
import subprocess
import sys
from .data import root
from .report import by_key
from .sets import datasets
from .variable_inputs import artifact, base

wave = os.environ.get("ATLAS_INTAKE", "ninth")
expected, projects = {
    "ninth": (215, 8), "tenth": (180, 11), "eleventh": (313, 10), "twelfth": (178, 11),
    "thirteenth": (91, 13),
    "fourteenth": (466, 18),
    "fifteenth": (91, 16),
    "sixteenth": (27, 6),
    "seventeenth": (81, 4),
    "eighteenth": (35, 9),
}[wave]
intake = datasets[wave]
pairs = by_key(wave + "-pairs")
repos = sorted({r["repo"] for r in pairs.values()})
cache = root / wave
dest = root / ("prospective" if wave == "ninth" else "prospective-" + wave)


def descriptions():
    from .fresh import build

    build.PROJECTS = {p: v[0] for p, v in intake.items()}
    fields = dict(build.reports(cache))
    for k, row in pairs.items():
        assert build.digest(fields[k]) == row["fields_sha256"], k
    return {k: fields[k]["description"] or "" for k in pairs}


def fetch_reports():
    from fetch import fetch

    for p in intake:
        # The archive fetcher prints issues[0] unconditionally. Require the
        # independently checked empty snapshot instead for this zero cohort.
        if (wave, p) in {("fifteenth", "TAVERNA"), ("seventeenth", "EVENTMESH"), ("seventeenth", "METRON")}:
            page = json.loads((cache / "jira" / p / "00000.json").read_bytes())
            assert page["startAt"] == page["total"] == 0 and page["issues"] == []
            assert not any(key.startswith(p + "-") for key in pairs)
            print(p, 0, "verified empty snapshot", flush=True)
            continue
        fetch(cache, p)
    print("verified descriptions", len(descriptions()), flush=True)


def mirror(repo):
    pins = dict(intake.values())
    path = cache / (repo + ".git")
    cache.mkdir(exist_ok=True)
    if not path.exists() and wave in ("seventeenth", "eighteenth"):
        raise FileNotFoundError("Prepare filtered pin_trees mirrors before the project pass")
    if not path.exists():
        subprocess.run(
            [
                "git",
                "clone",
                "--bare",
                "--single-branch",
                "--no-tags",
                f"https://github.com/apache/{repo}.git",
                path,
            ],
            check=True,
        )
    subprocess.run(
        ["git", "-C", path, "cat-file", "-e", pins[repo] + "^{commit}"], check=True
    )
    link = root / path.name
    if not link.exists() and not link.is_symlink():
        link.symlink_to(path, target_is_directory=True)
    assert link.samefile(path)


def project(repo):
    import html
    import re
    from .slice_inputs import prepare, compile_graphs
    from .ancestry import expand
    from .receiver_features import analyze as receiver
    from .slice_features import analyze as slices

    assert repo in repos
    fields = descriptions()
    mirror(repo)
    rows = [r for r in pairs.values() if r["repo"] == repo]
    for stage in "prepare_external remote producer handoff gaps valueflow carriers scenarios".split():
        subprocess.run(
            [sys.executable, "-Bm", "atlas." + stage, root, repo], check=True
        )
    for r in rows:
        d = artifact(r, "remote")
        assert d["anchors"] == d["all_logs"][:10] and d["stack"] == d["all_frames"][:10]
        positions = set()
        for cls, name, stem, line in re.findall(
            r"\b([\w.$]+)\.([\w$<>]+)\(([\w$]+)\.java:(\d+)\)",
            html.unescape(html.unescape(fields[r["issue"]])),
        ):
            if name == "<init>":
                name = cls.split("$")[-1].split(".")[-1]
            if name.startswith("lambda$"):
                name = name.split("$")[1]
            if 0 < int(line) < 2**31:
                positions.add(f"{stem}\t{name}\t{int(line)}")
        save_json(
            dest / "roots" / (r["issue"] + ".gz"),
            {
                "anchors": d["all_logs"],
                "stack": d["all_frames"],
                "lines": sorted(positions),
            },
        )
    prepare(wave, rows)
    out = base / "receiver"
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["javac", "-proc:none", "-d", out, "runtime/VariableGraph.java"], check=True
    )
    todo = [p for r in rows if (p := expand(dict(r, origin="slice"), "receiver"))]
    compile_graphs(out, wave, todo, True)
    for r in rows:
        k = r["issue"]
        for name, fn in (("slices", slices), ("receivers", receiver)):
            save_json(root / name / repo / (k + ".gz"), dict(fn(r, fields[k]), issue=k))
    print("prior inputs", repo, len(rows), flush=True)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".writing")
    tmp.write_bytes(
        gzip.compress(
            json.dumps(data, sort_keys=True, separators=(",", ":")).encode(), mtime=0
        )
    )
    tmp.replace(path)


def write_csv(path, rows):
    tmp = path.with_suffix(".writing")
    with tmp.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def write_text(path, lines):
    tmp = path.with_suffix(".writing")
    tmp.write_bytes(gzip.compress("".join(lines).encode(), mtime=0))
    tmp.replace(path)


def prior():
    import numpy as np
    from .receiver_rank import (
        history,
        assemble,
        train,
        evaluate,
        get,
        channels,
        scores,
        rank,
        waves,
    )
    from threadpoolctl import threadpool_limits

    with threadpool_limits(limits=1):
        training = history()
        assert len(training) == 387
        fitted = train(training)
        stages = []
        check = by_key(wave + "-overlap")
        known = by_key("receivers-test")
        assert set(pairs) == set(check) and not set(known).intersection(pairs)
        assert not {r[0]["repo"] for r in training}.intersection(repos)
        verified = set()
        for phase in [*waves, wave]:
            for row in assemble(phase):
                old = phase != wave
                rec, names, labels, options = evaluate(
                    fitted, row, {} if old else check, True
                )
                k = rec["issue"]
                _, _, data = get(rec)
                assert data["values"].keys() <= set(names)
                x = np.array(
                    [data["values"].get(m, [0] * len(channels)) for m in names],
                    dtype=np.float64,
                ).reshape(-1, len(channels))
                v = scores(options["upstream"], x)["initialized"]
                assert np.isfinite(v).all() and (v >= 0).all()
                if old:
                    assert k not in verified and rank(v, labels) == int(
                        known[k]["initialized"]
                    ), k
                    verified.add(k)
                    continue
                assert verified == known.keys() and len(verified) == 200
                d = artifact(rec, "remote")
                assert rec["repo"] == pairs[k]["repo"] == check[k]["repo"]
                assert set(d["gold"]).intersection(names) == {
                    m for m, y in zip(names, labels, strict=True) if y
                }
                assert len(set(names)) == len(names)
                primary = rec["strict6"] and rec["clean"]
                duplicate = any(
                    check[k]["within_" + f] for f in ("raw", "words", "source")
                )
                stages.append(
                    {
                        j: rec[j]
                        for j in (
                            "issue",
                            "repo",
                            "scope",
                            "strict",
                            "frame_gold",
                            "strict6",
                            "clean",
                            "outside",
                            "gold",
                            "methods",
                            "pool",
                            "retrieved",
                        )
                    }
                    | dict(
                        primary=int(primary),
                        unique=int(primary and not duplicate),
                        initialized=rank(v, labels),
                        old_dropped=len(data["dropped"]),
                    )
                )
                folder = dest / "prior"
                folder.mkdir(parents=True, exist_ok=True)
                write_text(
                    folder / (k + "-features.tsv.gz"),
                    [
                        "issue\tscope\tmethod\tinitialized\n",
                        *(
                            f"{k}\tall\t{m}\t{s:.17g}\n"
                            for m, s in zip(names, v, strict=True)
                        ),
                    ],
                )
                write_text(
                    folder / (k + "-targets.tsv.gz"),
                    ["issue\tmethod\n", *(f"{k}\t{m}\n" for m in d["gold"])],
                )
        assert (
            len(stages) == len(pairs) == expected
            and {r["issue"] for r in stages} == pairs.keys()
        )
        write_csv(dest / "eligibility.csv", sorted(stages, key=lambda x: x["issue"]))
        if wave != "ninth":
            observations = []
            for key, pair in sorted(pairs.items()):
                path = dest / "roots" / (key + ".gz")
                inputs = json.loads(gzip.decompress(path.read_bytes()))
                observations.append(
                    dict(
                        issue=key,
                        repo=pair["repo"],
                        parent=pair["parent"],
                        logger=len(inputs["anchors"]),
                        stack=len(inputs["stack"]),
                        frames=len(inputs["lines"]),
                    )
                )
            write_csv(dest / "root-counts.csv", observations)
        print(
            "verified historical control",
            len(verified),
            "new intake",
            len(stages),
            flush=True,
        )


def main():
    if not __debug__ or os.getenv("PYTHONHASHSEED") != "0":
        raise RuntimeError("Enable assertions and set PYTHONHASHSEED=0")
    assert len(pairs) == expected and len(repos) == projects
    stage = sys.argv[2]
    if stage == "fetch":
        fetch_reports()
    elif stage == "prior":
        prior()
    elif stage == "projects":
        for repo in sys.argv[3:] or repos:
            project(repo)
    else:
        raise ValueError(stage)


if __name__ == "__main__":
    main()
