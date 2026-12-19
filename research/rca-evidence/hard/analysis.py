"""Recompute paired, grouped, uncertainty and stage summaries for Apache only."""

from common_h import HERE, by, read, indexed, write
from ledger import hit
import sys
from collections import Counter

sys.path.insert(0, str(HERE.parent / "quality"))
from statistics_paired import sign


def interval(rows, score):
    # A stratified issue bootstrap is exactly a multinomial over the {-1, 0, 1} outcomes in each repository.
    import numpy as np

    rng = np.random.default_rng(20261219)
    diff = np.zeros(20000)
    for _, part in sorted(by(rows, "repo").items()):
        v, c = np.unique([score(r) for r in part], return_counts=True)
        diff += rng.multinomial(len(part), c / len(part), size=len(diff)) @ v
    return [
        round(float(z), 3) for z in np.percentile(100 * diff / len(rows), [2.5, 97.5])
    ]


def cases():
    ledger = indexed(read("ledger.csv"))
    rows = [r for r in ledger.values() if r["split"] in ["test", "fresh"]]
    wide = indexed(read("wide.csv"))
    prior = indexed(read("prior.csv"))
    expanded = indexed(read("expanded.csv")) if (HERE / "expanded.csv").exists() else {}
    selector = indexed(read("selector.csv"))
    labels = indexed(read("labels_v2.csv"))
    other = [
        indexed(read(name + ".csv"))
        for name in ("relaxed", "intake_counts", "stability", "intake", "header_ranks")
        if (HERE / (name + ".csv")).exists()
    ]
    for r in rows:
        k = r["issue"]
        for table in other:
            assert all(r[j] == table[k][j] for j in r.keys() & table[k].keys())
            r.update(table[k])
        r["strict_original"] = int(
            int(r["strict_clean"]) and int(r["unmodified"]) and int(r["no_token"])
        )

        r.update(selector[k])
        r.update(labels[k])
        w = wide[k]
        assert int(w["bm"]) == int(r["diag"]) or (
            int(w["bm"]) > 350 and r["diag"] == "0"
        )
        r.update(
            {
                "wide_" + z: v
                for z, v in w.items()
                if z not in ["issue", "repo", "split", "pool", "cohort"]
            }
        )
        r.update(prior[k])
        if expanded:
            r.update(
                {
                    ("expanded_" + z if z in ["pool", "covered"] else z): v
                    for z, v in expanded[k].items()
                }
            )
    return rows


def split(rows):
    hard = [r for r in rows if r["cohort"] == "hard"]
    assert len(rows) == 2060 and len(hard) == 928 and len(by(rows, "repo")) == 8
    yield "group", "all", rows
    yield "group", "hard", hard
    for name in [
        "strict",
        "hard_clean",
        "strict_clean",
        "strict_original",
        "unmodified",
        "no_token",
        "text_miss",
    ]:
        yield "group", name, [r for r in hard if int(r[name])]
    yield "group", "single_fix", [r for r in hard if r["targets"] == "1"]
    yield "group", "single_file", [r for r in hard if r["patch_files"] == "1"]
    yield "group", "multi_issue", [r for r in hard if int(r["patch_files"]) > 1]
    yield "group", "one_line", [r for r in hard if r["events"] == "1"]
    yield "group", "no_flow", [r for r in hard if not int(r["flow_sites"])]
    yield "group", "has_flow", [r for r in hard if int(r["flow_sites"])]
    for tag in [
        "repo",
        "split",
        "signal",
        "symptom",
        "symptom_v2",
        "label_source",
        "cut_hint",
        "changed",
        "patch_kind",
        "binding",
        "distance",
    ]:
        for k, g in sorted(by(hard, tag).items()):
            yield tag, k, g


def pair(part, left, right, ci=False, cut=10):
    v = [hit(r, right, cut) - hit(r, left, cut) for r in part]

    def cluster(key):
        d = Counter()
        for r, z in zip(part, v):
            d[(r["repo"], r[key])] += z
        return d

    projects = cluster("repo")
    templates = cluster("template_group")
    n = len(part)
    diff = 100 * sum(v) / n
    lo, hi = (
        interval(part, lambda r: hit(r, right, cut) - hit(r, left, cut))
        if ci
        else ("", "")
    )
    return dict(
        n=n,
        A=left,
        B=right,
        top=cut,
        a=sum(hit(r, left, cut) for r in part),
        b=sum(hit(r, right, cut) for r in part),
        wins=v.count(1),
        losses=v.count(-1),
        delta_pp=round(diff, 4),
        lo=lo,
        hi=hi,
        p_case=float(f"{sign(v):.12g}"),
        projects=len(projects),
        positive=sum(x > 0 for x in projects.values()),
        negative=sum(x < 0 for x in projects.values()),
        p_project=round(sign(list(projects.values())), 10),
        templates=len(templates),
        p_template=float(f"{sign(list(templates.values())):.10g}"),
    )


def run():
    data = cases()
    models = "logs diag throw priority frame_rank locations calls_rank full shuffled no_stack_edges no_flow special_text special_graph diag_mask locations_mask full_mask calls_mask ensemble adj_vote flow_vote field_vote pool_text_only pool_with_sites pool_with_edges wide_bm wide_file wide_forward wide_reverse wide_both wide_rewire wide_bm_mask wide_file_mask wide_both_mask freq cochange no_cochange prior_graph conditioned freq_mask cochange_mask prior_graph_mask conditioned_mask".split()
    controls = [
        ("logs", "diag"),
        ("diag", "locations"),
        ("locations", "full"),
        ("locations", "calls_rank"),
        ("calls_rank", "full"),
        ("shuffled", "full"),
        ("special_text", "special_graph"),
        ("locations_mask", "full_mask"),
        ("full", "full_mask"),
        ("diag_mask", "locations_mask"),
        ("diag", "wide_file"),
        ("wide_file", "wide_both"),
        ("wide_rewire", "wide_both"),
        ("locations", "freq"),
        ("freq", "cochange"),
        ("cochange", "prior_graph"),
        ("prior_graph", "conditioned"),
        ("full", "prior_graph"),
        ("full_mask", "prior_graph_mask"),
    ]
    for tag in ("symptom", "symptom_v2", "binding", "signal"):
        for panel, default in [("simple", "diag"), ("trained", "locations")]:
            name = panel + "_" + tag
            models.append(name)
            controls.append((default, name))
    if "lex_w" in data[0]:
        models += "lex_w sham_w local_w graph_w lex_w_mask graph_w_mask graph_w_narrow graph_w_no_expansion".split()
        controls += [
            ("lex_w", "graph_w"),
            ("lex_w", "sham_w"),
            ("local_w", "graph_w"),
            ("sham_w", "graph_w"),
            ("full", "graph_w"),
            ("graph_w_narrow", "graph_w"),
            ("graph_w_no_expansion", "graph_w"),
            ("lex_w_mask", "graph_w_mask"),
        ]
    controls += [
        ("logs", "throw"),
        ("throw", "diag"),
        ("locations", "graph_w"),
        ("lex_w", "local_w"),
    ]
    if "joint_walk" in data[0]:
        for group in ("joint", "hive", "hadoop"):
            a, b, c, d = [
                group + "_" + key for key in ("local", "fake", "walk", "graph")
            ]
            models.extend([a, b, c, d])
            controls.extend([(a, c), (b, c), (a, d), (c, d)])
    if "add_headers" in data[0]:
        variants = "error_only first uncapped expanded_format add_frames add_types add_headers add_jvm strict_jvm".split()
        models += variants
        controls.extend(("logs", k) for k in variants)
        controls.extend(
            [
                ("add_headers", "throw"),
                ("add_headers", "add_jvm"),
                ("add_jvm", "diag"),
                ("add_frames", "diag"),
                ("strict_jvm", "add_jvm"),
            ]
        )
    models += "header_text header_calls loose_text loose_calls".split()
    controls.extend(
        [
            ("header_text", "header_calls"),
            ("loose_text", "loose_calls"),
            ("header_text", "loose_text"),
            ("header_calls", "loose_calls"),
        ]
    )
    totals = []
    pairs = []
    stages = []
    for group, k, part in split(data):
        pref = dict(group=group, label=k)
        stage = dict(**pref, n=len(part))
        for field in [
            "events",
            "matched_events",
            "routed_events",
            "sites",
            "matched_stack",
            "flow_sites",
            "typed_flow_sites",
            "actual_resolved",
            "code_connected",
            "in_via_flow",
            "in_field",
            "in_named_stack",
            "in_via_logger",
            "can_text_only",
            "can_with_sites",
            "can_with_edges",
            "covered",
            "base_text_covered",
            "expanded_covered",
        ]:
            if field in part[0]:
                stage[field] = sum(int(r[field]) > 0 for r in part)
        stage["full10"] = sum(hit(r, "full") for r in part)
        stage["full1"] = sum(hit(r, "full", 1) for r in part)
        stages.append(stage)
        for tag in models:
            n = len(part)
            values = [int(r[tag]) for r in part]
            totals.append(
                dict(
                    **pref,
                    model=tag,
                    n=n,
                    top1=values.count(1),
                    top3=sum(0 < v <= 3 for v in values),
                    top10=sum(0 < v <= 10 for v in values),
                    top30=sum(0 < v <= 30 for v in values),
                    pct=round(100 * sum(0 < v <= 10 for v in values) / n, 3),
                    mrr30=round(sum(1.0 / v for v in values if 0 < v <= 30) / n, 6),
                )
            )
        for left, right in controls:
            for cut in (
                [1, 10]
                if group == "group"
                and k in ["hard", "all", "strict", "hard_clean", "strict_clean"]
                else [10]
            ):
                pairs.append(
                    dict(
                        **pref,
                        **pair(
                            part,
                            left,
                            right,
                            group == "group"
                            and k
                            in ["hard", "all", "strict", "hard_clean", "strict_clean"]
                            and cut == 10,
                            cut,
                        ),
                    )
                )
    # Holm family over all distinct symptom labels for each model pair on Top-10.
    for r in pairs:
        r["holm_symptom"] = ""
    for group in ("symptom", "symptom_v2"):
        for left, right in controls:
            ranked = sorted(
                [
                    r
                    for r in pairs
                    if r["group"] == group and r["A"] == left and r["B"] == right
                ],
                key=lambda x: x["p_case"],
            )
            last = 0
            for i, r in enumerate(ranked):
                last = max(last, min(1, r["p_case"] * (len(ranked) - i)))
                r["holm_symptom"] = float(f"{last:.10g}")
    write("classes.csv", totals)
    write("paired.csv", pairs)
    write("stages.csv", stages)
    curve = []
    for g, k, p in split(data):
        if g == "group" and k in ["all", "hard", "strict"]:
            for s in ["bm", "file", "forward", "reverse", "both", "rewire"]:
                z = "wide_" + s
                for c in [10, 100, 350, 500, 1000, 2000, 3000, "equal"]:

                    def success(r, name=z):
                        return hit(r, name, int(r["pool"]) if c == "equal" else c)

                    vs = [success(r) - success(r, "wide_file") for r in p]
                    d = Counter()
                    for r, a in zip(p, vs):
                        d[r["repo"]] += a
                    curve.append(
                        dict(
                            group=k,
                            method=s,
                            budget=c,
                            n=len(p),
                            hits=sum(success(r) for r in p),
                            union_narrow=sum(
                                success(r) or int(r["covered"]) > 0 for r in p
                            ),
                            vs_file_win=vs.count(1),
                            vs_file_loss=vs.count(-1),
                            p_project=round(sign(list(d.values())), 8),
                            mean_candidates=round(
                                sum(int(r[z + "_" + str(c)]) for r in p) / len(p), 2
                            )
                            if c != 10
                            else "",
                        )
                    )
    write("curve.csv", curve)
    print(len(data), len(totals), len(pairs), len(curve))


if __name__ == "__main__":
    run()
