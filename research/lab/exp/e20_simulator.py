"""E20 simulator: under which conditions does a dependency graph help root-cause ranking?

Question
    Real benchmarks gave no clear gain from a dependency graph. A simulator with exact ground
    truth lets us map the conditions (a phase diagram) and tells which real benchmark we would
    need. Only `custom()` is used: no variant is scored on the real cases. The real dataset
    supplies one thing: the pre-window trace graph of its first case (topology T1). All
    telemetry is simulated. The simulator reads no label.

Hypothesis
    A graph helps only when the root is NOT the loudest node (its own telemetry is lost or
    quieter than its callers: crashed or silent dependency, "loud victims"), and only if the
    graph is mostly right. When the root is the loudest node, plain max-z is already best and a
    graph can only add noise. A wrong graph is worse than no graph.

Support / refutation
    Support: a clear region of the grid where graph methods beat no-graph by >= 10 points and
    a region (root loudest) where they do not; the gain shrinks as graph error e grows and a
    permuted graph falls below no-graph. Refutation: graph methods beat no-graph also when the
    root is loudest, or keep the gain with a permuted graph (then the gain is not from the
    structure).

Model (one case = one vector of z over n services; no individual requests are simulated)
    Topology: DAG, services indexed in topological order, A[i,j]=1 when i calls j; every edge
    has a call probability c_ij (random: U(0.3, 1); real graph: call count / largest out-count
    of the caller, clipped to [0.3, 1]). T1 = real trace graph, back edges dropped in DFS order
    (nodes visited in sorted name order). T2 = random layered DAG: depth+1 layers, n services,
    out-degree mean `fan` (edges go to the next layer with weight 4, to deeper layers weight 1;
    every non-entry service gets at least one caller). Entry services = nodes without callers.
    The root r is drawn uniformly from all services.
    Edge transmission:  T_ij ~ Bernoulli(p_up * c_ij) for every edge, drawn per case.
    Masking:            M_i  ~ Bernoulli(p_mask) per service (caller handles the error:
                        retry, fallback, cache; it shows nothing and passes nothing up).
    Signal amplitude:   e_r = m (own fault effect, sigma units)
                        e_i = (1 - M_i) * a * max_j T_ij * s_j   for i != r   (callees first,
                        solved by relaxation; max, not sum, so that amplitudes cannot explode)
                        s_j = e_j for j != r, and s_r = g * e_r  (loud victim: callers of the
                        root see g times the root's own amplitude, then a per hop).
    Observed score:     z_i = e_i * 1[not lost if i = r] + eps_i + w * f * l_i
                        eps_i ~ N(0,1) independent noise; f ~ N(0,1) common workload factor,
                        l_i ~ U(0, 1.5) loading of service i, w its strength (nuisance);
                        lost ~ Bernoulli(q): the root's own telemetry is missing, its z is
                        noise only, but the effect still propagates to its callers.
    Parameters: m fault magnitude; a attenuation per hop; p_up propagation probability;
    p_mask masking probability; g loud-victim gain; q root telemetry loss; w workload
    nuisance; e graph error; n_services, depth, fan topology.
    Defaults: m=4, a=0.7, p_up=0.7, p_mask=0.1, g=1.5, q=0.2, w=0.5, e=0.3, n=30, depth=4,
    fan=2.5.

Methods (all compared on identical simulated cases; z = own score, A^ = believed graph)
    nograph   : score = z.
    ppr       : personalized PageRank on caller->callee edges, restart 0.15, restart vector
                max(z,0) normalized, 40 power iterations, dangling mass returns to restart.
    frontier  : z >= 3 and no callee with z >= 3; frontier nodes rank first by z, then the rest by z.
    residual  : z_i - max(max z of callees, 0).
    inferred  : mean z of callers - mean z of callees (0 for an empty set).
    hybrid    : max(rank_norm(z), rank_norm(inferred)); ties are broken by the mean of both.
    Each graph method runs on 3 graphs: the true one ("name"), a permuted one ("name@wrong",
    node identities permuted, a control that should fail), and a partly wrong one
    ("name@partial", round(e*E) edges corrupted: each is dropped, and with prob 0.5 also
    replaced by a random spurious edge). Top-1 is tie-aware (credit 1/k for a k-way tie).

Sweeps (LAB_SIM_CASES cases per cell, default 300; Wilson 95% interval on Top-1):
    S1 p_up x g; S2 q x g; S3 graph error e; S4 depth x n (and T1 real topology);
    S5 workload w; S6 masking p_mask. Seeds are fixed per (sweep, cell).

Result: custom() returns the tables, a calibration block, and machine-made `findings`.
"""
import os
import time

import numpy as np

META = {"id": "e20", "title": "Simulator: when does a dependency graph help ranking?",
        "datasets": ["RE3-OB", "RE3-TT"], "baseline": "nograph"}

DEFAULTS = dict(m=4.0, a=0.7, p_up=0.7, p_mask=0.1, g=1.5, q=0.2, w=0.5, e=0.3,
                n=30, depth=4, fan=2.5, topo="T2")
GRAPH_METHODS = ["ppr", "frontier", "residual", "inferred", "hybrid"]
METHODS = ["nograph"] + [m + s for s in ("", "@wrong", "@partial") for m in GRAPH_METHODS]


def build(ctx):  # nothing is ranked on real cases; this experiment is custom() only
    return {}


# ----------------------------------------------------------------------------- topology
def dag_from_graph(graph):
    """Real graph {caller: {callee: weight}} -> (A, c) in topological order; back edges dropped (DFS)."""
    nodes = sorted(set(graph) | {b for d in graph.values() for b in d})
    state = {x: 0 for x in nodes}  # 0 new, 1 on stack, 2 done
    kept, post = [], []
    for start in nodes:
        if state[start]:
            continue
        state[start] = 1
        stack = [(start, iter(sorted(graph.get(start, {}))))]
        while stack:
            node, it = stack[-1]
            for nxt in it:
                if state[nxt] == 1:
                    continue  # back edge: dropped
                kept.append((node, nxt))
                if state[nxt] == 0:
                    state[nxt] = 1
                    stack.append((nxt, iter(sorted(graph.get(nxt, {})))))
                    break
            else:
                state[node] = 2
                post.append(node)
                stack.pop()
    order = {x: i for i, x in enumerate(reversed(post))}  # reverse postorder = topological
    n = len(nodes)
    A = np.zeros((n, n), bool)
    c = np.zeros((n, n))
    for a_, b_ in set(kept):
        A[order[a_], order[b_]] = True
        c[order[a_], order[b_]] = graph[a_][b_]
    top = np.maximum(c.max(1, keepdims=True), 1e-9)
    c = np.where(A, np.clip(c / top, 0.3, 1.0), 0.0)
    return A, c


def layered_dag(rng, n, depth, fan):
    layers = depth + 1
    n = max(n, layers)
    counts = np.ones(layers, int) + rng.multinomial(n - layers, np.ones(layers) / layers)
    layer = np.repeat(np.arange(layers), counts)
    d = layer[None, :] - layer[:, None]
    W = np.where(d == 1, 4.0, np.where(d > 1, 1.0, 0.0))
    P = np.minimum(1.0, fan * W / np.maximum(W.sum(1, keepdims=True), 1e-9))
    A = rng.random((n, n)) < P
    for j in np.where((~A.any(0)) & (layer > 0))[0]:
        A[rng.choice(np.where(layer == layer[j] - 1)[0]), j] = True
    return A, np.where(A, rng.uniform(0.3, 1.0, (n, n)), 0.0)


# ----------------------------------------------------------------------------- simulation
def simulate(rng, A, c, p):
    n = len(A)
    root = int(rng.integers(n))
    T = A & (rng.random((n, n)) < p["p_up"] * c)
    keep = rng.random(n) >= p["p_mask"]
    e = np.zeros(n)
    e[root] = p["m"]
    s = e.copy()
    s[root] = p["g"] * p["m"]
    for _ in range(n):
        new = p["a"] * (T * s[None, :]).max(1) * keep
        new[root] = p["m"]
        s_new = new.copy()
        s_new[root] = p["g"] * p["m"]
        done = np.array_equal(s_new, s)
        e, s = new, s_new
        if done:
            break
    own = e.copy()
    if rng.random() < p["q"]:
        own[root] = 0.0
    z = own + rng.normal(size=n) + p["w"] * rng.normal() * rng.uniform(0, 1.5, n)
    return z, root


def wrong_graph(rng, A):
    perm = rng.permutation(len(A))
    B = np.zeros_like(A)
    B[np.ix_(perm, perm)] = A
    return B


def partial_graph(rng, A, e):
    B = A.copy()
    edges = np.argwhere(A)
    k = int(round(e * len(edges)))
    if k == 0:
        return B
    n = len(A)
    for idx in rng.choice(len(edges), k, replace=False):
        B[edges[idx][0], edges[idx][1]] = False
        if rng.random() < 0.5:
            i, j = rng.integers(n, size=2)
            if i != j:
                B[i, j] = True
    return B


# ----------------------------------------------------------------------------- methods
def _rank_norm(x):
    return (np.argsort(np.argsort(x, kind="stable"), kind="stable") + 1) / len(x)


def method_scores(z, B, kinds):
    """Scores for the requested graph methods on believed graph B (bool caller->callee)."""
    out = {}
    Bf = B.astype(float)
    outdeg, indeg = Bf.sum(1), Bf.sum(0)
    for k in kinds:
        if k == "ppr":
            r = np.clip(z, 0, None) + 1e-9
            r /= r.sum()
            P = Bf / np.maximum(outdeg, 1)[:, None]
            dang = (outdeg == 0).astype(float)
            x = r.copy()
            for _ in range(40):
                x = 0.15 * r + 0.85 * (P.T @ x + dang @ x * r)
            out[k] = x
        elif k == "frontier":
            loud = z >= 3
            out[k] = z + 1000.0 * (loud & ~((Bf @ loud) > 0))
        elif k == "residual":
            sub = np.where(B, np.clip(z, 0, None)[None, :], 0.0).max(1)
            out[k] = z - sub
        elif k in ("inferred", "hybrid"):
            inf = (Bf.T @ z) / np.maximum(indeg, 1) - (Bf @ z) / np.maximum(outdeg, 1)
            if k == "inferred":
                out[k] = inf
            else:
                rz, ri = _rank_norm(z), _rank_norm(inf)
                out[k] = np.maximum(rz, ri) + 1e-3 * (rz + ri) / 2
    return out


def credit(score, root):
    return 0.0 if (score > score[root]).any() else 1.0 / float((score == score[root]).sum())


def wilson(p, n, zc=1.96):
    if n == 0:
        return [0.0, 1.0]
    d = 1 + zc * zc / n
    mid = (p + zc * zc / (2 * n)) / d
    half = zc * np.sqrt(p * (1 - p) / n + zc * zc / (4 * n * n)) / d
    return [round(float(max(0, mid - half)), 3), round(float(min(1, mid + half)), 3)]


def run_cell(seed, params, cases, real):
    rng = np.random.default_rng(seed)
    total = np.zeros(len(METHODS))
    diag = {"root_not_loudest": 0.0, "root_below3": 0.0, "frac_z_ge3": 0.0}
    for _ in range(cases):
        if params["topo"] == "T1" and real is not None:
            A, c = real
        else:
            A, c = layered_dag(rng, params["n"], params["depth"], params["fan"])
        z, root = simulate(rng, A, c, params)
        graphs = {"": A, "@wrong": wrong_graph(rng, A), "@partial": partial_graph(rng, A, params["e"])}
        row = [credit(z, root)]
        for suffix in ("", "@wrong", "@partial"):
            sc = method_scores(z, graphs[suffix], GRAPH_METHODS)
            row += [credit(sc[k], root) for k in GRAPH_METHODS]
        total += row
        diag["root_not_loudest"] += float((z > z[root]).any())
        diag["root_below3"] += float(z[root] < 3)
        diag["frac_z_ge3"] += float((z >= 3).mean())
    top1 = {m: round(float(v / cases), 3) for m, v in zip(METHODS, total)}
    ci = {m: wilson(float(v / cases), cases) for m, v in zip(METHODS, total)}
    return top1, ci, {k: round(v / cases, 3) for k, v in diag.items()}


# ----------------------------------------------------------------------------- sweeps
def sweep_defs(has_real):
    S = {}
    S["S1_pup_x_g"] = [dict(p_up=p, g=g, q=0.0) for p in (0.2, 0.4, 0.6, 0.8, 1.0) for g in (0.5, 1, 1.5, 2, 3)]
    S["S2_loss_q"] = [dict(q=q, g=g) for g in (1.0, 2.0) for q in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)]
    S["S3_graph_error_e"] = [dict(e=e) for e in (0.0, 0.1, 0.2, 0.3, 0.5)]
    S["S4_depth_x_n"] = [dict(depth=d, n=n) for d in (2, 4, 6) for n in (10, 30, 100)]
    if has_real:
        S["S4_depth_x_n"].append(dict(topo="T1"))
    S["S5_workload_w"] = [dict(w=w) for w in (0.0, 0.5, 1.0, 2.0, 4.0)]
    S["S6_masking"] = [dict(p_mask=p) for p in (0.0, 0.2, 0.4, 0.6, 0.8)]
    return S


def key_of(over):
    return "|".join(f"{k}={v}" for k, v in over.items())


def best_graph(t, suffix=""):
    return max(t[m + suffix] for m in GRAPH_METHODS)


def findings_from(res):
    out = []
    # S1: smallest g where frontier beats nograph by 10 points, per p_up
    s1 = res["S1_pup_x_g"]
    for p in sorted({r[0]["p_up"] for r in s1}):
        rows = sorted((r for r in s1 if r[0]["p_up"] == p), key=lambda r: r[0]["g"])
        hit = next((r[0]["g"] for r in rows if r[1]["frontier"] - r[1]["nograph"] >= 0.10), None)
        out.append(f"S1 p_up={p}: smallest g where frontier beats no-graph by >=10 points = {hit}")
    cannot = [key_of({"p_up": r[0]["p_up"], "g": r[0]["g"]}) for r in s1
              if r[1]["nograph"] >= 0.9 and best_graph(r[1]) - r[1]["nograph"] < 0.05]
    needed = [key_of({"p_up": r[0]["p_up"], "g": r[0]["g"]}) for r in s1 if best_graph(r[1]) - r[1]["nograph"] >= 0.10]
    out.append(f"S1: {len(cannot)}/{len(s1)} cells 'graph cannot help' (no-graph >=0.9 and best true-graph method gain <0.05): {cannot}")
    out.append(f"S1: {len(needed)}/{len(s1)} cells 'graph helps' (best of 5 true-graph methods beats no-graph by >=10 points): {needed}")
    # S2
    for g in sorted({r[0]["g"] for r in res["S2_loss_q"]}):
        rows = sorted((r for r in res["S2_loss_q"] if r[0]["g"] == g), key=lambda r: r[0]["q"])
        lose = next((r[0]["q"] for r in rows if r[1]["frontier"] < r[1]["nograph"]), None)
        hyb = next((r[0]["q"] for r in rows if r[1]["hybrid"] - r[1]["frontier"] >= 0.05), None)
        gain = next((r[0]["q"] for r in rows if best_graph(r[1]) - r[1]["nograph"] >= 0.10), None)
        out.append(f"S2 g={g}: smallest q with frontier below no-graph = {lose}; hybrid above frontier by >=5 points = {hyb}; "
                   f"best graph method beats no-graph by >=10 points = {gain}")
    # S3
    rows = sorted(res["S3_graph_error_e"], key=lambda r: r[0]["e"])
    base = rows[0][1]
    lost = next((r[0]["e"] for r in rows if best_graph(r[1], "@partial") - r[1]["nograph"] < 0.05), None)
    out.append(f"S3: gain of best partial-graph method over no-graph at e=0 is {best_graph(base, '@partial') - base['nograph']:+.3f}; "
               f"smallest e where the gain falls below 5 points = {lost}")
    out.append(f"S3: permuted graph: best method {best_graph(base, '@wrong'):.3f} vs no-graph {base['nograph']:.3f} "
               f"(frontier@wrong {base['frontier@wrong']:.3f}, residual@wrong {base['residual@wrong']:.3f})")
    # S4
    gains = sorted(((best_graph(r[1]) - r[1]["nograph"], key_of(r[0])) for r in res["S4_depth_x_n"]))
    out.append(f"S4: smallest gain {gains[0][0]:+.3f} at {gains[0][1]}; largest gain {gains[-1][0]:+.3f} at {gains[-1][1]}")
    # S5
    rows = sorted(res["S5_workload_w"], key=lambda r: r[0]["w"])
    out.append(f"S5: no-graph top1 w={rows[0][0]['w']}: {rows[0][1]['nograph']:.3f} -> w={rows[-1][0]['w']}: {rows[-1][1]['nograph']:.3f}; "
               f"best graph method {best_graph(rows[0][1]):.3f} -> {best_graph(rows[-1][1]):.3f}")
    # S6
    rows = sorted(res["S6_masking"], key=lambda r: r[0]["p_mask"])
    out.append(f"S6: p_mask={rows[0][0]['p_mask']}: frontier {rows[0][1]['frontier']:.3f}, no-graph {rows[0][1]['nograph']:.3f}; "
               f"p_mask={rows[-1][0]['p_mask']}: frontier {rows[-1][1]['frontier']:.3f}, no-graph {rows[-1][1]['nograph']:.3f}")
    return out


def real_topology(ctx):
    """Pre-window trace graph of the first case as a DAG; None when there are no traces."""
    from research.lab import core, graphs
    info = {"source": None}
    try:
        if ctx.has_traces:
            _, views = core.open_dataset(ctx)
            view = next(views())
            graph = graphs.trace_graph(view)
            view.release()
            if graph:
                A, c = dag_from_graph(graph)
                info.update(source="trace_graph", n=int(len(A)), edges=int(A.sum()))
                return (A, c), info
    except Exception as error:  # never crash on odd data
        info["error"] = f"{type(error).__name__}: {error}"[:200]
    info["source"] = "none (no traces or empty graph): T1 cell skipped"
    return None, info


def real_prevalence(ctx, limit=5):
    """Label-free descriptive statistic of the real post-window scores: share of services with z >= 3."""
    from research.lab import core, signals
    values = []
    try:
        _, views = core.open_dataset(ctx)
        for i, view in enumerate(views()):
            if i >= limit:
                break
            sc = signals.metric_scores(view)
            if sc:
                values.append(float((np.array(list(sc.values())) >= 3).mean()))
            view.release()
    except Exception:
        pass
    return round(float(np.mean(values)), 3) if values else None


def custom(ctx):
    started = time.time()
    cases = int(os.environ.get("LAB_SIM_CASES", "300"))
    real, topo_info = real_topology(ctx)
    defs = sweep_defs(real is not None)
    tables, ci95, diag, raw = {}, {}, {}, {}
    for si, (name, cells) in enumerate(defs.items()):
        raw[name] = []
        tables[name], ci95[name], diag[name] = {}, {}, {}
        for ci_, over in enumerate(cells):
            params = {**DEFAULTS, **over}
            top1, ci, dg = run_cell([ctx.seed, si, ci_], params, cases, real)
            key = key_of(over)
            tables[name][key], ci95[name][key], diag[name][key] = top1, ci, dg
            raw[name].append((over, top1))
    # calibration: presets are chosen from the structure of the model, not from labels
    presets = {
        "root_loudest": dict(g=1.0, q=0.0, p_up=0.5, p_mask=0.2),
        "caller_louder": dict(g=2.5, q=0.0, p_up=0.8, p_mask=0.1),
        "root_silent": dict(g=2.0, q=0.6, p_up=0.8, p_mask=0.1),
    }
    calibration = {"presets": {}, "real_share_services_z_ge3": real_prevalence(ctx)}
    for pi, (name, over) in enumerate(presets.items()):
        top1, ci, dg = run_cell([ctx.seed, 99, pi], {**DEFAULTS, **over}, cases, real)
        calibration["presets"][name] = {"params": over, "top1": top1, "ci95_nograph": ci["nograph"], "diag": dg,
                                        "gain_best_true_graph_vs_nograph": round(best_graph(top1) - top1["nograph"], 3)}
    real_share = calibration["real_share_services_z_ge3"]
    if real_share is not None:
        closest = min(calibration["presets"], key=lambda k: abs(calibration["presets"][k]["diag"]["frac_z_ge3"] - real_share))
        calibration["label_free_closest_preset_by_share_z_ge3"] = closest
    calibration["notes"] = [
        "Presets are fixed in advance from the model structure. 'root_loudest': g=1, q=0, the root is the loudest "
        "node in most cases, the graph cannot help (P(root not loudest) is in diag). 'caller_louder' and 'root_silent': "
        "callers react more than the root (g>1) or the root telemetry is lost (q>0); the root is quieter than its "
        "callers and a graph is required.",
        "The real share of services with metric z>=3 uses a max over several metric kinds and is only a rough, "
        "label-free scale check; it does not identify g or q. The real labels are not used.",
        "Region rule used in findings: 'graph cannot help' = no-graph Top-1 >= 0.9; 'graph required' = best of the "
        "5 true-graph methods beats no-graph by >= 10 points (an optimistic best-of-5 choice).",
    ]
    findings = findings_from(raw)
    for name, entry in calibration["presets"].items():
        findings.append(f"calibration {name}: no-graph {entry['top1']['nograph']:.3f}, best true-graph "
                        f"{best_graph(entry['top1']):.3f}, P(root not loudest)={entry['diag']['root_not_loudest']}")
    findings.append("benchmark needed: cases where the root is quiet (own telemetry lost or callers louder), a graph with "
                    "error e below the S3 threshold, and the exact ground-truth root; a benchmark where the root is "
                    "the loudest node cannot show a graph gain.")
    return {"cases_per_cell": cases, "topology_T1": topo_info, "defaults": DEFAULTS, "methods": METHODS,
            "top1": tables, "ci95": ci95, "diag": diag, "calibration": calibration, "findings": findings,
            "split": "no labels used; real data gives only the pre-window trace graph of the first case",
            "sim_seconds": round(time.time() - started, 1)}
