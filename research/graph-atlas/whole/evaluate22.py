"""Check all seven committed orders against the same direct labels."""
import csv
from itertools import groupby
import lzma
from pathlib import Path
import sys

from atlas.ninth import pairs, dest, wave, write_csv
from atlas.symptoms22 import ARMS
from whole.choice import HEADER
from whole.evaluate20 import CUTS, grade, indexed, paired, read

ROOT = Path("whole/results/twentysecond")
OUTPUT = ROOT / "evaluation"
PRIMARY_MODEL = "common"
ORDERS = ("registered", "distant", *ARMS)


def results(group, rows):
    n = len(rows)
    need = (4 * n + 4) // 5
    for name in ORDERS:
        report = paired(rows, "distant_hit", name + "_hit")
        secondary = paired(rows, "registered_hit", name + "_hit")
        report.update({"vs_registered_" + k: v for k, v in secondary.items()
                       if k not in ("alternative", "n", "projects")})
        main = group == "primary" and name == PRIMARY_MODEL
        yield dict(group=group, model=name, **report, need=need if n else "",
                   shortfall=max(0, need - report["alternative"]) if n else "",
                   pass80=int(report["alternative"] >= need) if main and n else "",
                   unmapped=sum(not r["mapped"] for r in rows),
                   enclosing_included=sum(0 < r["old_" + name] <= 10 for r in rows))


def summaries(rows):
    primary = [r for r in rows if r["panel"]]
    groups = {
        "primary": primary,
        "far": [r for r in primary if r["distance"] == "far"],
        "no_path": [r for r in primary if r["distance"] == "no_path"],
        "without_commons": [r for r in primary if r["non_commons"]],
        "including_repeats": [r for r in rows if r["including_repeats"]],
        "repeated": [r for r in rows if r["including_repeats"] and not r["unique"]],
        "outside": [r for r in primary if r["outside"]],
        "strict_audited": [r for r in rows if r["primary"] and r["audited"]],
        "strict_all": [r for r in rows if r["primary"]],
        "original_difficult": [r for r in rows if r["separate"] and r["difficulty"]],
        "all_audited": [r for r in rows if r["audited"]],
        "original_separate": [r for r in rows if r["separate"]],
        "related": [r for r in rows if not r["audited"]],
        "related_difficult": [r for r in rows if not r["audited"] and r["difficulty"]],
        "old_mask": [r for r in rows if r["old_panel"]],
        "all": rows,
    }
    write_csv(OUTPUT / "summary.csv", [x for g, part in groups.items() for x in results(g, part)])
    write_csv(OUTPUT / "projects.csv", [dict(repo=p, **s)
              for g in ("primary", "strict_audited", "all")
              for p in sorted({r["repo"] for r in rows})
              for s in results(g, [r for r in groups[g] if r["repo"] == p])])
    effects = []
    for group in ("all", "all_audited", "related", "primary"):
        for subset in ("all", "labeled"):
            cohort = [r for r in groups[group] if subset == "all" or r["gold"]]
            for cut in CUTS:
                for kind in ("root", "path"):
                    effect = paired(cohort, "full_" + kind, cut + "_" + kind)
                    effects.append(dict(group=group, subset=subset, cut=cut, endpoint=kind, **effect))
    write_csv(OUTPUT / "effects.csv", effects)


def main():
    assert __debug__ and wave == "twentysecond"
    assert (dest / "replay.commit").read_text().strip() == sys.argv[2] and len(sys.argv[2]) == 40
    audit = indexed(ROOT / "all-audit.csv")
    prior = indexed(ROOT / "prior-audit.csv")
    overlap = indexed(Path("results/twentysecond-overlap.csv"))
    assert overlap.keys() == pairs.keys()
    graphs = indexed(ROOT / "graphs.csv", ("issue", "view"))
    receipts = indexed(ROOT / "receipts.csv", ("issue", "model"))
    families = indexed(Path("results/twentysecond-families.csv"), ("repo",))
    sensitivity = {r["issue"]: r for p in (dest / "sensitivity").glob("*.csv") for r in read(p)}
    assert len(graphs) == 2 * len(pairs) and len(receipts) == len(ORDERS) * len(pairs)
    assert audit.keys() == prior.keys() == sensitivity.keys() == pairs.keys()
    cases, edits = [], []
    with lzma.open(ROOT / "methods.tsv.xz", "rt") as f:
        table = csv.reader(f, delimiter="\t")
        assert next(table) == HEADER
        for key, part in groupby(table, lambda r: r[0]):
            g = graphs[key, "all"]
            rec = {m: receipts.pop((key, m)) for m in ORDERS}
            family = families[g["repo"]]
            c, local = grade(key, list(part), audit.pop(key), prior.pop(key), g, rec,
                             family, sensitivity.pop(key), orders=ORDERS)
            o = overlap[key]
            duplicate = any(o["within_" + f] for f in ("raw", "words", "source"))
            assert c["unique"] == int(c["primary"] and not duplicate)
            c["including_repeats"] = c["panel"]
            c["panel"] *= c["unique"]
            c["non_commons"] = int(family["non_commons"])
            assert c["prior_root"] == int(int(graphs[key, "prior"]["extra_deep_receiver_roots"]) > 0)
            cases.append(c)
            edits.extend(local)
    assert len(cases) == len(pairs) and not receipts and not audit and not sensitivity and not prior
    for field in ("audited_separate", "non_commons"):
        assert sum(c["audited" if field == "audited_separate" else field] for c in cases) == sum(
            int(r["linked"]) * int(r[field]) for r in families.values())
    OUTPUT.mkdir(exist_ok=True)
    write_csv(OUTPUT / "cases.csv", cases)
    if edits:
        write_csv(OUTPUT / "edits.csv", edits)
    summaries(cases)
    print("verified", len(cases), "cases", len(edits), "direct mapped labels")


if __name__ == "__main__":
    main()
