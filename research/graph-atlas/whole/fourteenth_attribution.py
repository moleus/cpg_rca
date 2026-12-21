"""Exploratory breakdown after all predictions have been frozen.

Separate candidate availability, actual witness evidence and final hits.
"""

import csv
import lzma
from collections import Counter, defaultdict
from itertools import groupby

from fourteenth_tables import BASE, ROOT, hit, indexed, save, table


def main():
    eligibility = indexed(BASE / "eligibility.csv")
    observed = indexed(BASE / "observations.csv")
    reviews = {
        r["issue"]: r for r in table(ROOT / "results/fourteenth-review-audit.csv")
    }
    assert len(reviews) == 79 and set(reviews) == {
        k for k, r in eligibility.items() if int(r["primary"])
    }
    labels = defaultdict(dict)
    with lzma.open(BASE / "decisions.tsv.xz", "rt") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            key = r["issue"]
            if key in reviews and r["view"] == "all" and r["edit"] == "1":
                assert r["id"] not in labels[key]
                labels[key][r["id"]] = r
    audits = indexed(BASE / "all-audit.csv")
    choices = indexed(BASE.parent / "choice/fourteenth/cases.csv")
    edited = []
    by_case = []
    with lzma.open(BASE / "methods.tsv.xz", "rt") as f:
        reader = csv.reader(f, delimiter="\t")
        keys = next(reader)
        index = {
            k: keys.index("all_" + k)
            for k in ("values", "receiver", "deep_values", "deep_receiver")
        }
        for key, group in groupby(reader, lambda r: r[0]):
            if key not in reviews:
                continue
            ref = audits[key]
            original = eligibility[key]
            review = reviews[key]
            assert all(
                original[c] == review[c]
                for c in ("repo", "retrieved", "gold", "initialized")
            )
            coverage = (
                "none"
                if original["retrieved"] == "0"
                else ("all" if original["retrieved"] == original["gold"] else "some")
            )
            subset = []
            for row in group:
                marked = labels[key].get(row[1])
                if marked is None:
                    continue
                attrs = {
                    "issue": key,
                    "id": row[1],
                    "method": row[2],
                    "in_prior": int(bool(row[4])),
                    "declaration": int(not row[1].startswith("u")),
                    **{c: int(row[j]) for c, j in index.items()},
                    **{
                        k: marked[k]
                        for k in (
                            "unchecked_kind",
                            "checked_kind",
                            "unchecked_rank",
                            "checked_rank",
                        )
                    },
                }
                subset.append(attrs)
                edited.append(attrs)
            assert len(subset) == int(ref["mapped"]) == len(labels[key])
            assert sum(r["in_prior"] for r in subset) <= int(original["retrieved"])
            assert all(
                sum(r[c] > 0 for r in subset) == int(ref[c + "_targets"]) for c in index
            )
            added = [r for r in subset if not r["in_prior"]]
            ranks = [int(r["checked_rank"]) for r in subset]
            obs = observed[key]
            row = {
                "issue": key,
                "repo": ref["repo"],
                "prior_coverage": coverage,
                "mechanism": review["hypothesis"],
                "one_log": int(obs["recognized"] == "1"),
                "stack_match": int(int(obs["stack"]) > 0),
                "limits_bind": int(
                    int(obs["limited_anchors"]) + int(obs["limited_stack"]) > 0
                ),
                "old_hit": hit(original["initialized"]),
                "pool": int(ref["pool"]),
                "mapped": len(subset),
                "restored": len(added),
                "restored_with_bonus": sum(r["checked_kind"] != "none" for r in added),
                "restored_hit": int(any(hit(r["checked_rank"]) for r in added)),
                "prior_candidate_hit": int(
                    any(hit(r["checked_rank"]) and r["in_prior"] for r in subset)
                ),
                **{c: int(any(r[c] > 0 for r in subset)) for c in index},
                "bonus": int(any(r["checked_kind"] != "none" for r in subset)),
                "initialized": hit(ref["initialized"]),
                "context": hit(choices[key]["context"]),
                "flow": hit(choices[key]["flow"]),
                "checked": hit(min(ranks, default=0)),
            }
            assert row["checked"] == max(
                row["restored_hit"], row["prior_candidate_hit"]
            )
            by_case.append(row)
    sites = {
        r["issue"]: r for r in table(BASE / "site-cases.csv") if r["view"] == "all"
    }
    for row in by_case:
        assert row["checked"] == hit(sites[row["issue"]]["checked"])
    assert len(by_case) == 79
    assert Counter(r["prior_coverage"] for r in by_case) == {
        "none": 15,
        "some": 19,
        "all": 45,
    }
    save("primary-access", by_case)
    save("primary-edits", edited)
    groups = defaultdict(list)
    for row in by_case:
        groups["primary"].append(row)
        for k in (
            "prior_coverage",
            "mechanism",
            "one_log",
            "stack_match",
            "limits_bind",
        ):
            groups[k + "/" + str(row[k])].append(row)
    summary = []
    for group, rows in groups.items():
        summary.append(
            {
                "group": group,
                "n": len(rows),
                "any_mapped": sum(r["mapped"] > 0 for r in rows),
                "any_restored": sum(r["restored"] > 0 for r in rows),
                "any_restored_bonus": sum(r["restored_with_bonus"] > 0 for r in rows),
                **{k: sum(r[k] for r in rows) for k in list(rows[0])[7:]},
            }
        )
    save("primary-access-groups", summary)


if __name__ == "__main__":
    assert __debug__
    main()
