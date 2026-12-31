"""Small synthetic counterexamples. No fitting, rankings, or tie breaking from labels."""
from fractions import Fraction
from itertools import combinations
import json
from statistics import mean

from agreement import compare
from evidence import HERE, digest, require

SYN = HERE / "synthetic"


def selections(scores, k):
    require(0 < k <= len(scores), "budget")
    order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    cutoff = scores[order[k-1]]
    higher = [i for i in order if scores[i] > cutoff]
    tied = [i for i in order if scores[i] == cutoff]
    return [frozenset(higher + list(extra)) for extra in combinations(tied, k - len(higher))]


def evaluate(selection, row):
    family = list(map(frozenset, row["minimal"]))
    union = frozenset().union(*family)
    proxy = frozenset(row["proxy"])
    return {"any": bool(selection & union), "all": union <= selection,
            "sufficient": any(g <= selection for g in family),
            "proxy_any": bool(selection & proxy), "proxy_all": proxy <= selection}


def average(values):
    return round(float(mean(values)), 6)


def measure(choices, truth):
    eligible = {c: r for c, r in truth.items() if "minimal" in r}
    per_case = {}
    for case, row in eligible.items():
        events = [evaluate(pick, row) for pick in choices[case]]
        per_case[case] = {m: {"stable": int(events[0][m]), "min": int(all(e[m] for e in events)),
                              "uniform": float(Fraction(sum(e[m] for e in events), len(events))),
                              "max": int(any(e[m] for e in events))}
                          for m in events[0]}
    summary = {m: {key: average([r[m][key] for r in per_case.values()])
                   for key in ("stable", "min", "uniform", "max")}
               for m in next(iter(per_case.values()))}
    swaps = {}
    for m in ("any", "all"):
        diffs = {c: r["proxy_" + m]["stable"] - r[m]["stable"] for c,r in per_case.items()}
        swaps[m] = {"inflated": sorted(c for c,d in diffs.items() if d == 1),
                    "lost": sorted(c for c,d in diffs.items() if d == -1)}
    return {"n": len(eligible), "excluded": {c:r["status"] for c,r in truth.items() if c not in eligible},
            "rates": summary, "stable_proxy_vs_reference": swaps, "cases": per_case}


def mock_form(truth, edits):
    form = []
    for case, model in truth.items():
        value = edits.get(case, model.get("minimal", model.get("status")))
        form.append({"case": case, "basis": "simulation",
                     "status": value if isinstance(value, str) else "localizable",
                     "sets": [] if isinstance(value, str) else [[str(i) for i in s] for s in value]})
    return form


def run():
    raw = (SYN / "pre.json").read_bytes()
    scores = json.loads(raw)
    choices = {k: {c: selections(s, k) for c,s in scores.items()} for k in (1, 3)}
    truth = json.loads((SYN / "ground_truth.json").read_text())
    require(scores.keys() == truth.keys(), "panel")
    for case, row in truth.items():
        for group in row.get("minimal", []) + [row["proxy"]]:
            require(group and set(group) <= set(range(len(scores[case]))), case)
    simulated = json.loads((SYN / "disagreements.json").read_text())
    return {"pre_sha256": digest(raw), "budgets": {str(k): measure(v, truth) for k,v in choices.items()},
            "simulated_agreement": compare(mock_form(truth, simulated["sim1"]),
                                            mock_form(truth, simulated["sim2"]))}
