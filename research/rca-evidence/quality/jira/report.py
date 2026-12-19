"""Offline summaries. Each ticket appears once within each stratum."""

import argparse
from collections import defaultdict
from pathlib import Path

from inventory import DEEP, FRESH, HERE, SOURCES, exposure, read, scan, write

MODES = [
    "selected",
    "first",
    "body",
    "header",
    "masked",
    "without_build",
    "uncapped",
    "expanded",
    "frame_only",
    "frame_tokens",
    "first_frame",
    "frame_files",
    "throw_tokens",
    "minimal",
    "plus_frame",
    "sham",
    "plus_throw",
    "diagnostic",
    "description",
]


def index(path):
    rows = read(path)
    out = {r["issue"]: r for r in rows}
    assert len(out) == len(rows)
    return out


def numbers(row):
    return {k: v if k in ("issue", "repo", "split") else int(v) for k, v in row.items()}


def load():
    data = index(HERE / "inventory.csv.gz")
    ranked = index(HERE / "ranks.csv")
    exposure_rows = index(HERE / "frame_names.csv")
    official = {}
    strict = {}
    for folder, _ in SOURCES:
        official.update(index(folder / "issues.csv"))
        strict.update(
            {r["issue"]: r for r in read(folder / "links.csv") if r["strict"] == "1"}
        )
    assert (
        len(official) == 77212 and data.keys() == strict.keys() and len(data) == 34683
    )
    assert {k for k, x in data.items() if int(x["frames"])} == exposure_rows.keys()
    assert {
        k for k, x in data.items() if x["split"] in ("fresh", "test")
    } == ranked.keys() and len(ranked) == 2060
    for k, item in data.items():
        row = numbers(item)
        assert row["repo"] == strict[k]["repo"] and row["java_m"] == int(
            strict[k]["java_m"]
        )
        assert row["events"] == int(official[k]["log_lines"]) and row["frames"] == int(
            official[k]["frames"]
        )
        assert 0 <= row["unique"] <= row["events"] <= row["lines"]
        assert row["extra"] == row["bare_logger"] + row["other_level"] + row["later"]
        assert row["frame_lines"] <= row["frames"]
        assert row["throw_kept"] <= row["throw_lines"]
        assert row["selected_chars"] + row["cut_chars"] <= row["chars"]
        names = (
            numbers(exposure_rows[k])
            if k in exposure_rows
            else {"frame_match": 0, "first_frame_match": 0, "donor_match": 0}
        )
        assert names["first_frame_match"] <= names["frame_match"] <= bool(row["frames"])
        data[k] = {**row, **names}
    for split, folder in (("test", DEEP), ("fresh", FRESH)):
        obs = index(folder / "observations.csv")
        history = index(folder / "chronology.csv")
        events = index(folder / "event_counts.csv")
        files = index(folder / f"files_{split}.csv")
        anchors = defaultdict(set)
        for ref in read(folder / f"sites_{split}.csv"):
            anchors[ref["issue"]].add(int(ref["event"]))
        assert set(files) == {k for k, r in ranked.items() if r["split"] == split}
        for k, r in files.items():
            row = data[k]
            assert row["events"] and row["repo"] == ranked[k]["repo"] == r["repo"]
            assert all(
                row[field] == int(events[k][field])
                for field in ("events", "unique", "timed", "build_like")
            )
            assert anchors[k] <= set(range(row["events"]))
            assert bool(anchors[k]) == bool(int(r["sites"]))
            ranks = numbers(ranked[k])
            assert ranks["selected"] == int(obs[k]["full"]) == int(r["bm25"])
            assert ranks["first"] == int(obs[k]["first"])
            for name in ("body", "header", "masked", "without_build"):
                ranks[name] = int(obs[k][name])
            assert all(0 <= ranks[n] <= 30 for n in MODES)
            if not row["frames"]:
                assert (
                    ranks["selected"] == ranks["plus_frame"] == ranks["sham"]
                    and not ranks["frame_only"]
                )
            for field, mode in [
                ("clipped", "uncapped"),
                ("extra", "expanded"),
                ("throw_out", "plus_throw"),
            ]:
                if not row[field]:
                    assert ranks[mode] == ranks["selected"]
            if row["events"] == 1:
                assert ranks["selected"] == ranks["first"]
            audit = history[k]
            assert int(audit["now"]) == row["events"]
            row.update(
                **ranks,
                matched=len(anchors[k]),
                known=int(events[k]["known_header"]),
                unmodified=audit["status"] == "verified" and audit["edits"] == "0",
                opening=int(audit["original"]),
            )
    return list(data.values())


def totals(label, rows):
    fields = [
        "chars",
        "events",
        "frames",
        "frame_lines",
        "alt_frame",
        "throw_lines",
        "throw_kept",
        "throw_out",
        "causes",
        "causes_kept",
        "more",
        "gap",
        "omit",
        "clipped",
        "cut_chars",
        "mixed",
        "extra",
        "other_level",
        "later",
        "bare_logger",
        "other_upper",
        "frame_match",
        "first_frame_match",
        "donor_match",
    ]
    out = {"group": label, "n": len(rows)}
    for field in fields:
        out[field] = sum(bool(r[field]) for r in rows)
    out.update(
        one=sum(r["events"] == 1 for r in rows),
        one_unique=sum(r["unique"] == 1 for r in rows),
        any_signal=sum(bool(r["frames"] or r["throw_lines"]) for r in rows),
        extra_only=sum(
            not r["events"]
            and bool(r["extra"])
            and not r["throw_lines"]
            and not r["frames"]
            for r in rows
        ),
        single_file=sum(r["java_m"] == 1 for r in rows),
    )
    for field in [
        "lines",
        "chars",
        "selected_chars",
        "events",
        "frames",
        "frame_lines",
        "throw_lines",
        "throw_kept",
        "causes",
        "causes_kept",
        "more",
        "clipped",
        "cut_chars",
        "mixed",
        "extra",
    ]:
        out["sum_" + field] = sum(r[field] for r in rows)
    return out


def coverage(data):
    repos = {r["repo"] for r in data if r["split"] != "-"}
    assert len(repos) == 10
    groups = {
        "all": data,
        "deep_repos": [r for r in data if r["repo"] in repos],
        "deep_sample": [r for r in data if r["split"] != "-"],
        "transfer": [r for r in data if r["split"] in ("fresh", "test")],
        "extra_projects": [r for r in data if r["repo"] not in repos],
    }
    for k in ("dev", "test", "fresh"):
        groups[k] = [r for r in data if r["split"] == k]
    for repo in sorted({r["repo"] for r in data}):
        groups[repo] = [r for r in data if r["repo"] == repo]
    for name, rows in groups.items():
        yield totals(name, rows)
        if name in ("all", "deep_repos", "extra_projects") or name not in (
            "deep_sample",
            "transfer",
            "dev",
            "test",
            "fresh",
        ):
            for flag, label in ((True, "selected"), (False, "excluded")):
                yield totals(
                    name + "_" + label, [r for r in rows if bool(r["events"]) == flag]
                )


def slices(rows):
    yield "all", rows
    for flag, label in (
        (lambda r: r["events"] == 1, "one"),
        (lambda r: r["events"] > 1, "many"),
        (lambda r: r["frames"], "frames"),
        (lambda r: not r["frames"], "no_frames"),
        (lambda r: r["frames"] and r["frame_match"], "target_frame"),
        (lambda r: r["frames"] and not r["frame_match"], "no_target_frame"),
        (lambda r: r["throw_lines"] and not r["throw_kept"], "lost_throw"),
        (lambda r: r["causes"], "causes"),
        (lambda r: r["clipped"], "clipped"),
        (lambda r: r["mixed"], "mixed"),
        (lambda r: r["more"], "stack_elision"),
        (lambda r: r["extra"], "extra"),
        (lambda r: r["known"], "known_class"),
        (lambda r: not r["known"], "no_known_class"),
        (lambda r: r["build_like"] == r["events"], "build_like_only"),
        (lambda r: r["matched"], "site"),
        (lambda r: not r["matched"], "no_site"),
        (lambda r: r["events"] == 1 and not r["matched"], "one_no_site"),
        (lambda r: r["frames"] and not r["matched"], "frames_no_site"),
        (lambda r: r["frames"] and r["matched"], "frames_site"),
        (lambda r: r["unmodified"], "unmodified"),
        (lambda r: r["opening"] == 0, "none_at_open"),
    ):
        yield label, [r for r in rows if flag(r)]


def impact(data):
    base = [r for r in data if r["split"] in ("fresh", "test")]
    groups = {
        "transfer": base,
        "test": [r for r in base if r["split"] == "test"],
        "fresh": [r for r in base if r["split"] == "fresh"],
    }
    for repo in sorted({r["repo"] for r in base}):
        groups[repo] = [r for r in base if r["repo"] == repo]
    for name, group in groups.items():
        for label, rows in slices(group):
            if name not in ("transfer", "test", "fresh") and label != "all":
                continue
            summary = {
                "group": name,
                "slice": label,
                "n": len(rows),
                "sites": sum(bool(r["matched"]) for r in rows),
                "events": sum(r["events"] for r in rows),
                "matched_events": sum(r["matched"] for r in rows),
            }
            baseline = {r["issue"] for r in rows if 0 < r["selected"] <= 10}
            for mode in MODES:
                hits = {r["issue"] for r in rows if 0 < r[mode] <= 10}
                yield {
                    **summary,
                    "mode": mode,
                    "top1": sum(r[mode] == 1 for r in rows),
                    "top10": len(hits),
                    "won": len(hits - baseline),
                    "lost": len(baseline - hits),
                }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--cache", type=Path)
    opt = parser.parse_args()
    if opt.cache:
        rows, _, hints = scan(opt.cache)
        for file, items in [
            ("inventory.csv.gz", rows),
            ("frame_names.csv", exposure(hints)),
        ]:
            assert [{k: str(v) for k, v in x.items()} for x in items] == read(
                HERE / file
            )
    data = load()
    for source, file in ((coverage, "coverage.csv"), (impact, "impact.csv")):
        results = list(source(data))
        if opt.save:
            write(HERE / file, results)
        assert [{k: str(v) for k, v in x.items()} for x in results] == read(HERE / file)
        print(file, len(results), "rows verified")


if __name__ == "__main__":
    main()
