"""Tail predictions conditional on exceeding a fixed threshold. Scores in natural logs."""

from common_a import cases, indexed, read, write, registry
import numpy as np
from scipy.special import log_ndtr
from scipy.optimize import minimize
from scipy.stats import genpareto


def log_surv(x, t, m, s):
    return log_ndtr((m - np.log(x)) / s) - log_ndtr((m - np.log(t)) / s)


def pmass(x, t, m, s):
    v = log_surv(x, t, m, s)
    d = log_surv(x + 1, t, m, s) - v
    return v + np.log(-np.expm1(np.minimum(d, -1.0e-15)))


def scores(x, z, t, discrete):
    e = x - t
    if discrete:
        p = 1 / (1 + e.mean())
        null = np.log(p) + (z - t) * np.log1p(-p)

        def pareto(v, alpha):
            return -alpha * np.log(v / t) + np.log(-np.expm1(-alpha * np.log1p(1 / v)))

        def logn(v, m, s):
            return pmass(v, t, m, s)

        a = minimize(lambda a: -pareto(x, a[0]).sum(), [1.0], bounds=[(0.001, 50.0)])
        assert a.success
        alpha = a.x[0]
    else:
        null = -np.log(e.mean()) - (z - t) / e.mean()

        def pareto(v, alpha):
            return np.log(alpha / t) - (alpha + 1) * np.log(v / t)

        def logn(v, m, s):
            return (
                -0.5 * ((np.log(v) - m) / s) ** 2
                - np.log(v * s * np.sqrt(2 * np.pi))
                - log_ndtr((m - np.log(t)) / s)
            )

        alpha = len(x) / np.log(x / t).sum()
    est = minimize(
        lambda a: -logn(x, *a).sum(),
        [np.log(t), 1.2],
        bounds=[(-20, 20), (0.08, 10)],
        method="Nelder-Mead",
        options=dict(maxiter=1200),
    )
    assert est.success
    return np.array([null, pareto(z, alpha), logn(z, *est.x)]).T, alpha, est.x


def gpd(x, t):
    v = x[x >= t] - t
    xi, _, s = genpareto.fit(v, floc=0)
    return xi, s


def run():
    data = cases()
    priorities = indexed(read("priority.csv"))
    assert set(priorities) == set(registry())
    x = np.array([int(priorities[k]["seconds"]) / 86400 for k in data])
    log = np.array([int(r["events"]) for r in data.values()], float)
    repos = np.array([r["repo"] for r in data.values()])
    projects = sorted(set(repos))
    evidence = indexed(read("evidence.csv"))
    for k in data:
        assert data[k]["events"] == evidence[k]["lines"]
        assert (
            evidence[k]["created"] == priorities[k]["created"]
            and evidence[k]["resolved"] == priorities[k]["resolution"]
        ), k
    head = []
    folds = []
    boot = []
    for name, v, limits in [("days", x, [30, 90, 180]), ("lines", log, [5, 10, 20])]:
        for t in limits:
            above = v >= t
            test = v[above]
            grp = repos[above]
            w, alpha, pars = scores(test, test, t, name == "lines")
            out = np.empty_like(w)
            for project in projects:
                mask = grp == project
                a, b, c = scores(test[~mask], test[mask], t, name == "lines")
                out[mask] = a
                folds.append(
                    dict(
                        measure=name,
                        threshold=t,
                        project=project,
                        n=sum(mask),
                        light=round(a[:, 0].sum(), 5),
                        pareto=round(a[:, 1].sum(), 5),
                        lognormal=round(a[:, 2].sum(), 5),
                        fitted_alpha=round(b, 5),
                        ln_mean=round(c[0], 5),
                        ln_sd=round(c[1], 5),
                    )
                )
            ext = {}
            if name == "days":
                xi, scale = gpd(v, t)
                loo = [gpd(v[repos != p], t)[0] for p in projects]
                ext = dict(
                    xi=round(xi, 5),
                    scale=round(scale, 4),
                    min_loo=round(min(loo), 5),
                    max_loo=round(max(loo), 5),
                )
                if t == 90:
                    rng = np.random.default_rng(20261219)
                    for b in range(500):
                        sampled = np.concatenate(
                            [
                                test[grp == p]
                                for p in rng.choice(projects, len(projects))
                            ]
                        )
                        s, sc = gpd(sampled, t)
                        boot.append(dict(rep=b, xi=round(s, 6), scale=round(sc, 6)))
            else:
                ext = {k: "" for k in ["xi", "scale", "min_loo", "max_loo"]}
            row = dict(
                measure=name,
                threshold=t,
                n=len(v),
                tail=len(test),
                share=round(test.sum() / v.sum(), 5),
                median=round(np.median(v), 4),
                p90=round(np.quantile(v, 0.9), 4),
                p99=round(np.quantile(v, 0.99), 4),
                max=round(max(v), 4),
                alpha=round(alpha, 4),
                **ext,
                light=round(out[:, 0].mean(), 5),
                pareto=round(out[:, 1].mean(), 5),
                lognormal=round(out[:, 2].mean(), 5),
            )
            head.append(row)
            print(row, flush=True)
    write("tail.csv", head)
    write("tail_projects.csv", folds)
    write("shape.csv", boot)
    print("95%", np.quantile([r["xi"] for r in boot], [0.025, 0.975]))


if __name__ == "__main__":
    run()
