"""E15 Fault fingerprint: can the fault TYPE be read from the top service, and does it tell which evidence to trust?

Question
    (A) From the metrics of one service, can we recognize the injected fault type (cpu, mem, disk,
        delay, loss, socket)? (B) Does the recognized type tell which metric kind localizes the fault?

Hypothesis
    Each fault type leaves a typical metric signature on the root service (cpu fault -> cpu metric,
    delay -> latency without resource change, loss -> errors or workload drop). A fixed rule can read
    this signature. If the signature is stable across systems, a learned classifier trained on other
    systems also works, and the type can route the ranking to the right metric family.

Part A, classification
    Evidence unit: one service of one case, fault window with the default windows (pre -300..0, post 0..180).
    Features: for each of the 8 metric kinds (cpu, mem, diskio, socket, error, latency-50, latency-90,
    workload) the robust z of the metric with the largest z of that kind, with the sign of its shift.
    The learned classifiers use sign * log1p(min(|z|, 1000)); the rule uses the raw z.
    Two choices of the service:
      top1    the service ranked first by metric_max_z (label-free; ties broken by service name)
      oracle  the true root service (upper bound; it needs the label)
    Rule (fixed in advance, threshold T = 3.0 in z; no tuning):
      1. if the largest z over the resource kinds {cpu, mem, diskio, socket} is >= T: the type is that kind
         (cpu->cpu, mem->mem, diskio->disk, socket->socket);
      2. else if the largest latency z (latency-50, latency-90, shift up) is >= T: delay;
      3. else if error z >= T, or the workload shift is negative with |z| >= T: loss;
      4. else "none" (counted as wrong).
    Learned: logistic regression (standardized, balanced, C=1.0) and random forest (default, 100 trees,
    random_state=0).
    Splits (no case that is scored enters the fit):
      LOSO  leave-one-system-out on RE2: train on RE2 of two systems of {OB, TT, SS}, test on RE2 of the third.
      EXT   external test: train on RE2 of all three systems without the "socket" rows (the five types
            that RE1 has), test on RE1-OB, RE1-TT, RE1-SS separately. RE1 cases are different cases from RE2.
      Modes of the learned classifier: oracle_to_oracle, oracle_to_top1 (train on true-service features,
      test on the label-free choice: the deployable case) and top1_to_top1.
    Reported: accuracy, n, uniform chance (1 / number of classes in the test set), majority-class rate,
    confusion matrix (rows true, columns predicted), and chosen_is_root_rate (how often the top1 service
    is the real root service; if it is low, the recognized type is a type of the wrong service).

Part B, routing
    Per dataset and fault type: Top-1 / MRR of metric_max_z restricted to one metric family (each single
    kind, "resource" = cpu+mem+diskio+socket, "latency" = latency-50+latency-90, "all"), scored with
    core.outcome on the fault windows. Then a routing test: rank with the family implied by the type
    (cpu->cpu, mem->mem, disk->diskio, socket->socket, delay->latency, loss->error+workload;
    "none" -> all): by the type read by the rule from the top1 service (label-free), and by the true
    type (oracle). Compare with the unrouted metric_max_z.

Support / refutation
    Support: the rule and the learned classifier are clearly above chance (1/6) on the held-out
    system, the oracle-to-top1 mode is not much worse than oracle-to-oracle, and routed Top-1 is
    above unrouted Top-1. Refutation: accuracy near chance on a held-out system, or the type is
    recognized only when the oracle service is used, or routing by the predicted type does not beat
    metric_max_z. Part A uses the fault TYPE label only for training folds and for scoring.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from research.lab import core, signals

META = {"id": "e15", "title": "Fault-type fingerprint of the top service and evidence routing",
        "datasets": ["RE2-OB"], "extra": ["RE2-TT", "RE2-SS", "RE1-OB", "RE1-TT", "RE1-SS"], "baseline": None}

DATASETS = ["RE2-OB", "RE2-TT", "RE2-SS", "RE1-OB", "RE1-TT", "RE1-SS"]
KINDS = ["cpu", "mem", "diskio", "socket", "error", "latency-50", "latency-90", "workload"]
TYPES = ["cpu", "mem", "disk", "delay", "loss", "socket"]
THRESHOLD = 3.0
RESOURCE = {"cpu": "cpu", "mem": "mem", "diskio": "disk", "socket": "socket"}
FAMILIES = {**{k: [k] for k in KINDS}, "resource": ["cpu", "mem", "diskio", "socket"],
            "latency": ["latency-50", "latency-90"], "all": KINDS}
ROUTE = {"cpu": "cpu", "mem": "mem", "disk": "diskio", "socket": "socket", "delay": "latency",
         "loss": ["error", "workload"], "none": "all"}


def fault_type(label) -> str | None:
    text = str(label).lower()
    for key, name in (("cpu", "cpu"), ("mem", "mem"), ("disk", "disk"), ("socket", "socket"),
                      ("delay", "delay"), ("latency", "delay"), ("loss", "loss")):
        if key in text:
            return name
    return None


def kind_table(view):
    """(abs z, signed z) as {service: {kind: z}} using the metric of each kind with the largest z."""
    table = signals.metric_table(view)
    if table.empty or "z" not in table:
        return {}, {}
    table = table.dropna(subset=["z"])
    table = table.loc[table.kind.isin(KINDS)]
    if table.empty:
        return {}, {}
    best = table.loc[table.groupby(["service", "kind"])["z"].idxmax()]
    absolute, signed = {}, {}
    for s, k, z, shift in zip(best.service, best.kind, best.z, best["shift"]):
        absolute.setdefault(s, {})[k] = float(z)
        signed.setdefault(s, {})[k] = float(z) * (1.0 if shift >= 0 else -1.0)
    return absolute, signed


def family_scores(absolute: dict, kinds) -> dict:
    out = {}
    for service, per in absolute.items():
        values = [per[k] for k in kinds if k in per]
        if values:
            out[service] = max(values)
    return out


def rule_predict(signed: dict) -> str:
    """Fixed rule on the signed z of one service ({kind: z}); threshold T = 3.0."""
    z = lambda k: signed.get(k, 0.0)  # noqa: E731
    resource = {k: abs(z(k)) for k in RESOURCE}
    best = max(resource, key=lambda k: (resource[k], -KINDS.index(k)))
    if resource[best] >= THRESHOLD:
        return RESOURCE[best]
    if max(z("latency-50"), z("latency-90")) >= THRESHOLD:
        return "delay"
    if abs(z("error")) >= THRESHOLD or z("workload") <= -THRESHOLD:
        return "loss"
    return "none"


def vector(signed: dict) -> list:
    return [float(np.sign(signed.get(k, 0.0)) * np.log1p(min(abs(signed.get(k, 0.0)), 1000.0))) for k in KINDS]


def top_service(absolute: dict, candidates) -> str | None:
    scores = family_scores(absolute, KINDS)
    if not scores:
        return None
    return sorted(candidates, key=lambda s: (-scores.get(s, -np.inf), s))[0]


def case_record(view, truth) -> dict:
    absolute, signed = kind_table(view)
    root = truth["service"]
    chosen = top_service(absolute, view.candidates)
    ftype = fault_type(truth["fault"])
    rec = {"dataset": view.dataset, "cid": view.cid, "type": ftype, "root": root, "chosen": chosen,
           "oracle": signed.get(root, {}), "top1": signed.get(chosen, {}) if chosen else {}}
    rec["rule_top1"] = rule_predict(rec["top1"])
    rec["rule_oracle"] = rule_predict(rec["oracle"])
    rec["family"] = {}
    for name, kinds in FAMILIES.items():
        o = core.outcome(family_scores(absolute, kinds), view.candidates, root)
        rec["family"][name] = (o["top1"], o["top3"], o["rr"])
    rec["routed"] = {}
    for tag, predicted in (("by_rule", rec["rule_top1"]), ("by_true_type", ftype)):
        fam = ROUTE.get(predicted, "all")
        kinds = FAMILIES[fam] if isinstance(fam, str) else fam
        o = core.outcome(family_scores(absolute, kinds), view.candidates, root)
        rec["routed"][tag] = (o["top1"], o["top3"], o["rr"])
    return rec


def _mean(values):
    arr = np.array(values, dtype=float)
    return {"top1": round(float(arr[:, 0].mean()), 4), "top3": round(float(arr[:, 1].mean()), 4),
            "mrr": round(float(arr[:, 2].mean()), 4), "n": int(len(arr))}


# ------------------------------------------------------------------------------ Part A helpers
def confusion(true, pred, labels):
    cols = labels + ["none"]
    matrix = {t: {p: 0 for p in cols} for t in labels}
    for t, p in zip(true, pred):
        if t in matrix:
            matrix[t][p if p in cols else "none"] += 1
    return matrix


def summarize_predictions(true, pred, labels):
    n = len(true)
    if n == 0:
        return None
    counts = pd.Series(true).value_counts()
    return {"accuracy": round(float(np.mean([t == p for t, p in zip(true, pred)])), 4), "n": n,
            "chance_uniform": round(1.0 / max(len(counts), 1), 4),
            "majority_rate": round(float(counts.iloc[0] / n), 4),
            "confusion": confusion(list(true), list(pred), labels)}


def _models(seed):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return {"logreg": lambda: make_pipeline(StandardScaler(), LogisticRegression(
                C=1.0, class_weight="balanced", max_iter=2000)),
            "random_forest": lambda: RandomForestClassifier(random_state=seed)}


def learned_eval(train, test, labels, seed):
    """train, test: lists of case records. Returns {mode: {model: summary}}."""
    out = {}
    factories = _models(seed)
    for mode, (src, dst) in {"oracle_to_oracle": ("oracle", "oracle"), "oracle_to_top1": ("oracle", "top1"),
                             "top1_to_top1": ("top1", "top1")}.items():
        usable_train = [r for r in train if r["type"] in labels and r[src]]
        usable_test = [r for r in test if r["type"] in labels and r[dst]]
        if len({r["type"] for r in usable_train}) < 2 or not usable_test:
            continue
        X = np.array([vector(r[src]) for r in usable_train])
        y = np.array([r["type"] for r in usable_train])
        Xt = np.array([vector(r[dst]) for r in usable_test])
        for name, make in factories.items():
            pred = make().fit(X, y).predict(Xt)
            out.setdefault(mode, {})[name] = summarize_predictions([r["type"] for r in usable_test], list(pred), labels)
    return out


def part_a(records: dict, seed: int):
    result = {"split_definitions": {
        "LOSO": "train on RE2 of two systems of {OB,TT,SS}, test on RE2 of the third system",
        "EXT": "train on RE2 of all available systems without socket rows, test on each RE1 dataset (different cases)",
        "choice": "top1 = service ranked first by metric_max_z (label-free); oracle = true root service"}}
    systems = [s for s in ("OB", "TT", "SS") if records.get(f"RE2-{s}")]
    loso = {}
    for held in systems:
        test = records[f"RE2-{held}"]
        train = [r for s in systems if s != held for r in records[f"RE2-{s}"]]
        entry = {"train_systems": [s for s in systems if s != held], "n_test": len(test),
                 "chosen_is_root_rate": round(float(np.mean([r["chosen"] == r["root"] for r in test])), 4),
                 "rule_top1": summarize_predictions([r["type"] for r in test], [r["rule_top1"] for r in test], TYPES),
                 "rule_oracle": summarize_predictions([r["type"] for r in test], [r["rule_oracle"] for r in test], TYPES)}
        if train:
            entry["learned"] = learned_eval(train, test, TYPES, seed)
        loso[f"test_RE2-{held}"] = entry
    result["LOSO"] = loso
    shared = [t for t in TYPES if t != "socket"]
    train = [r for s in systems for r in records[f"RE2-{s}"] if r["type"] != "socket"]
    ext = {}
    for s in ("OB", "TT", "SS"):
        test = [r for r in records.get(f"RE1-{s}", []) if r["type"] in shared]
        if not test:
            continue
        entry = {"n_test": len(test), "train_systems": systems,
                 "chosen_is_root_rate": round(float(np.mean([r["chosen"] == r["root"] for r in test])), 4),
                 "rule_top1": summarize_predictions([r["type"] for r in test], [r["rule_top1"] for r in test], shared),
                 "rule_oracle": summarize_predictions([r["type"] for r in test], [r["rule_oracle"] for r in test], shared)}
        if train:
            entry["learned"] = learned_eval(train, test, shared, seed)
        ext[f"RE1-{s}"] = entry
    result["EXT"] = ext
    return result


def part_b(records: dict):
    out = {}
    for name, recs in records.items():
        per_type = {}
        for ftype in sorted({r["type"] for r in recs if r["type"]}):
            sub = [r for r in recs if r["type"] == ftype]
            table = {fam: _mean([r["family"][fam] for r in sub]) for fam in FAMILIES}
            best = max(FAMILIES, key=lambda f: (table[f]["top1"], table[f]["mrr"]))
            per_type[ftype] = {"n": len(sub), "top1": {f: v["top1"] for f, v in table.items()},
                               "mrr": {f: v["mrr"] for f, v in table.items()}, "best_family_by_top1": best,
                               "routed_by_rule": _mean([r["routed"]["by_rule"] for r in sub]),
                               "routed_by_true_type": _mean([r["routed"]["by_true_type"] for r in sub]),
                               "unrouted": table["all"]}
        out[name] = {"by_type": per_type,
                     "overall": {"unrouted": _mean([r["family"]["all"] for r in recs if r["type"]]),
                                 "routed_by_rule": _mean([r["routed"]["by_rule"] for r in recs if r["type"]]),
                                 "routed_by_true_type": _mean([r["routed"]["by_true_type"] for r in recs if r["type"]])}}
    return out


def custom(ctx):
    notes = {"skipped": [], "unmapped_fault_labels": {}}
    records = {}
    for name in DATASETS:
        root = ctx.store.parent / name
        if not (root / "index.json").exists():
            notes["skipped"].append(name)
            continue
        _, views = core.open_dataset(ctx, name)
        truth = core.load_truth(ctx, name)
        recs = []
        for view in views():
            rec = case_record(view, truth[view.cid])
            view.release()
            if rec["type"] is None:
                notes["unmapped_fault_labels"][truth[view.cid]["fault"]] = \
                    notes["unmapped_fault_labels"].get(truth[view.cid]["fault"], 0) + 1
                continue
            recs.append(rec)
        records[name] = recs
    result = {"seed": ctx.seed, "skipped": notes["skipped"], "unmapped_fault_labels": notes["unmapped_fault_labels"],
              "n_cases": {k: len(v) for k, v in records.items()}, "rule_threshold_z": THRESHOLD,
              "classes": TYPES, "routing_map": ROUTE}
    if not records:
        result["note"] = "no dataset available"
        return result
    result["part_a"] = part_a(records, ctx.seed)
    result["part_b"] = part_b(records)
    return result


# ------------------------------------------------------------------------------ synthetic unit check
def _synthetic(seed=0):
    rng = np.random.default_rng(seed)
    signature = {"cpu": "cpu", "mem": "mem", "disk": "diskio", "socket": "socket",
                 "delay": "latency-90", "loss": "error"}
    records = {}
    for name in ("RE2-OB", "RE2-TT", "RE2-SS", "RE1-OB"):
        recs = []
        for i in range(36):
            t = TYPES[i % 6]
            if name.startswith("RE1") and t == "socket":
                continue
            signed = {k: float(rng.normal(0, 0.5)) for k in KINDS}
            signed[signature[t]] = 10.0 + float(rng.random())
            recs.append({"dataset": name, "cid": f"c{i}", "type": t, "root": "a", "chosen": "a" if i % 4 else "b",
                         "oracle": signed, "top1": signed if i % 4 else {k: float(rng.normal(0, 0.5)) for k in KINDS},
                         "rule_top1": rule_predict(signed), "rule_oracle": rule_predict(signed),
                         "family": {f: (1.0, 1.0, 1.0) for f in FAMILIES},
                         "routed": {"by_rule": (1.0, 1.0, 1.0), "by_true_type": (1.0, 1.0, 1.0)}})
        records[name] = recs
    return records


if __name__ == "__main__":
    records = _synthetic()
    a = part_a(records, 20261211)
    b = part_b(records)
    for held, entry in a["LOSO"].items():
        lr = entry["learned"]["oracle_to_oracle"]["logreg"]["accuracy"]
        print(held, "rule_oracle", entry["rule_oracle"]["accuracy"], "learned oracle->oracle", lr,
              "chance", entry["rule_oracle"]["chance_uniform"])
        assert entry["rule_oracle"]["accuracy"] == 1.0 and lr > 0.9
    ext = a["EXT"]["RE1-OB"]
    print("EXT RE1-OB n", ext["n_test"], "learned", ext["learned"]["oracle_to_oracle"]["random_forest"]["accuracy"])
    assert "socket" not in ext["rule_oracle"]["confusion"]
    assert b["RE2-OB"]["overall"]["unrouted"]["n"] == 36
    assert rule_predict({"cpu": 4.0, "latency-90": 20.0}) == "cpu"
    assert rule_predict({"latency-50": 5.0}) == "delay"
    assert rule_predict({"workload": -5.0}) == "loss"
    assert rule_predict({"cpu": 1.0}) == "none"
    print("synthetic check ok")
