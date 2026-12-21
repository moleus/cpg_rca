"""Case, project and scope summaries. The only primary test is all/primary/checked."""

import csv
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).parent / "results" / "fourteenth"
ROOT = BASE.parents[2]
SCOPES = ("primary", "unique", "outside", "clean", "internal_clean", "full")
VIEWS = ("prior", "all")
MODELS = (
    "checked",
    "unchecked",
    "initialized",
    "distance",
    "stored",
    "supplied",
    "hard",
)


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def indexed(path):
    rows = table(path)
    out = {x["issue"]: x for x in rows}
    assert len(rows) == len(out) == 466
    return out


def save(name, rows):
    with (BASE / (name + ".csv")).open("w") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def populations():
    meta = indexed(BASE / "eligibility.csv")
    overlap = indexed(ROOT / "results/fourteenth-overlap.csv")
    repos = sorted({r["repo"] for r in meta.values()})
    assert len(repos) == 18
    groups = {g: [] for g in SCOPES}
    for prefix in ("primary", "full"):
        for name in [*repos, "Maven", "non-Maven"]:
            groups[prefix + "/" + name] = []
    for k, r in meta.items():
        labels = ["full"]
        if int(r["clean"]):
            labels.append("clean")
            if not any(overlap[k]["within_" + x] for x in ("raw", "words", "source")):
                labels.append("internal_clean")
        if int(r["primary"]):
            labels.append("primary")
            if int(r["unique"]):
                labels.append("unique")
            if int(r["outside"]):
                labels.append("outside")
        for group in labels:
            groups[group].append(k)
            if group in ("full", "primary"):
                groups[group + "/" + r["repo"]].append(k)
                groups[
                    group
                    + ("/Maven" if r["repo"].startswith("maven-") else "/non-Maven")
                ].append(k)
        groups.setdefault("scope/" + r["scope"], []).append(k)
    assert [len(groups[g]) for g in ("clean", "internal_clean", "full/Maven")] == [
        459,
        439,
        156,
    ]
    return groups


def sign(blocks):
    # Exact two-sided sign flips of net hit differences, clustered by project.
    changes = Counter({0: 1})
    for x in blocks.values():
        if x:
            other = Counter()
            for v, n in changes.items():
                other[v + x] += n
                other[v - x] += n
            changes = other
    return sum(
        n for x, n in changes.items() if abs(x) >= abs(sum(blocks.values()))
    ) / sum(changes.values())


def observations(groups):
    raw = indexed(BASE / "observations.csv")
    expected = indexed(BASE / "root-counts.csv")
    for k, r in raw.items():
        assert all(
            r[j] == expected[k][i]
            for j, i in (
                ("anchors", "logger"),
                ("stack", "stack"),
                ("raw_positions", "frames"),
            )
        )
    rows = []
    for group, keys in groups.items():
        subset = [raw[k] for k in keys]
        base = {"group": group, "reports": len(keys)}
        for name in (
            "recognized",
            "frames",
            "distinct_frames",
            "elisions",
            "caused_by",
            "lines_over_2000",
            "chars_removed",
            "anchors",
            "stack",
            "raw_positions",
            "limited_anchors",
            "limited_stack",
            "first",
            "limit64",
            "limit128",
            "limit512",
            "uncapped",
            "frames1",
            "frames5",
            "frames10",
        ):
            base[name + "_reports"] = sum(int(r[name]) > 0 for r in subset)
            base[name + "_total"] = sum(int(r[name]) for r in subset)
        base["single"] = sum(r["recognized"] == "1" for r in subset)
        base["no_method"] = sum(r["anchors"] == r["stack"] == "0" for r in subset)
        for name in ("first", "limit64", "limit128", "limit512", "uncapped"):
            base[name + "_changed"] = sum(int(r[name + "_reordered"]) for r in subset)
            base[name + "_lost_all"] = sum(
                int(r["anchors"]) > 0 and not int(r[name]) for r in subset
            )
            base[name + "_lost"] = sum(int(r[name + "_lost"]) for r in subset)
            base[name + "_new"] = sum(int(r[name + "_new"]) for r in subset)
        rows.append(base)
    save("observation-groups", rows)


def hit(rank):
    return int(0 < int(rank) <= 10)


def compare(group, view, rows, baseline, model):
    a = b = gain = loss = 0
    blocks = Counter()
    for r in rows:
        first, last = hit(r[baseline]), hit(r[model])
        a += first
        b += last
        gain += first < last
        loss += first > last
        blocks[r["repo"]] += last - first
    return {
        "view": view,
        "group": group,
        "n": len(rows),
        "projects": len(blocks),
        "baseline": baseline,
        "model": model,
        "before": a,
        "after": b,
        "gain": gain,
        "loss": loss,
        "positive_projects": sum(n > 0 for n in blocks.values()),
        "negative_projects": sum(n < 0 for n in blocks.values()),
        "p_project": sign(blocks) if rows else "",
    }


def summarize(groups):
    summary = []
    paired = []
    site = table(BASE / "site-cases.csv")
    assert len(site) == 932
    data = {(r["issue"], r["view"]): r for r in site}
    assert len(data) == 932
    choice = indexed(BASE.parent / "choice/fourteenth/cases.csv")
    for key, c in choice.items():
        all_roots = data[key, "all"]
        assert all(
            all_roots[k] == c[k]
            for k in (
                "pool",
                "mapped",
                "initialized",
                "repo",
                "primary",
                "supplied",
                "stored",
                "hard",
                "distance",
            )
        )
        all_roots.update({name: c[name] for name in ("flow", "context")})
        all_roots["limited_checked"] = data[key, "prior"]["checked"]
        all_roots["limited_unchecked"] = data[key, "prior"]["unchecked"]
    for v in VIEWS:
        for group, keys in groups.items():
            rows = [data[k, v] for k in keys]
            out = {
                "view": v,
                "group": group,
                "n": len(rows),
                "projects": len({r["repo"] for r in rows}),
                "need": (4 * len(rows) + 4) // 5,
            }
            for k in (
                "gold",
                "mapped",
                "pool",
                "discounted",
                "discounted_edits",
                "fallback",
                *(
                    name
                    for name in site[0]
                    if name.startswith(
                        ("value_", "receiver_", "checked_", "unchecked_")
                    )
                ),
            ):
                out[k] = sum(int(r[k]) for r in rows)
            for k in (
                "mapped",
                "discounted",
                "discounted_edits",
                "values_targets",
                "receiver_targets",
                "deep_values_targets",
                "deep_receiver_targets",
                "raw_exact_targets",
                "raw_methods_targets",
            ):
                out["cases_" + k] = sum(int(r[k]) > 0 for r in rows)
            for name in (*MODELS, "context", "flow"):
                if name in ("context", "flow") and v == "prior":
                    out[name] = ""
                    continue
                out[name] = sum(hit(r[name]) for r in rows)
                if name != "checked":
                    paired.append(compare(group, v, rows, name, "checked"))
            if v == "all":
                for a, b in (
                    ("context", "flow"),
                    ("limited_checked", "checked"),
                    ("limited_unchecked", "unchecked"),
                ):
                    paired.append(compare(group, v, rows, a, b))
            summary.append(out)
    save("site-groups", summary)
    save("site-paired", paired)


if __name__ == "__main__":
    assert __debug__
    groups = populations()
    observations(groups)
    if "--observations" not in sys.argv:
        summarize(groups)
