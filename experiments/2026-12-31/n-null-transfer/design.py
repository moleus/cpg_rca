"""Finite discrete null/power calculations. No empirical inputs."""
from pathlib import Path
import json

import numpy as np
from scipy.stats import betabinom, binom

CUTS = {"nominal": .05, "first_Holm_gate": .05 / 6}
ICC = (0., .1, .3, .6)
MAX_P = 300
PAIRS = 5


def project(p, icc):
    x = np.arange(PAIRS + 1)
    if not icc:
        return binom.pmf(x, PAIRS, p)
    concentration = 1 / icc - 1
    return betabinom.pmf(x, PAIRS, p * concentration, (1-p) * concentration)


def survival(pmf):
    assert np.isclose(pmf.sum(), 1)
    return np.r_[np.cumsum(pmf[::-1])[::-1], 0.]


def threshold(tail, alpha):
    # The final sentinel means an unattainable cutoff.
    return int(np.flatnonzero(tail <= alpha + 1e-14)[0])


def power():
    rows, first = [], {}
    for rho in ICC:
        laws = [project(.5, 0), project(.5, rho), project(.625, rho)]
        totals = [np.ones(1)] * len(laws)
        for k in range(1, MAX_P + 1):
            totals = [np.convolve(a, b) for a, b in zip(totals, laws)]
            iid, null, alt = map(survival, totals)
            for label, alpha in CUTS.items():
                naive, calibrated = threshold(iid, alpha), threshold(null, alpha)
                assert calibrated == 0 or null[calibrated-1] > alpha
                key = f"{label}_{rho}"
                if key not in first and alt[calibrated] >= .8:
                    first[key] = dict(projects=k, bugs=25*k, null_size=float(null[calibrated]),
                                      power=float(alt[calibrated]), wins=calibrated)
                if k in (2, 8, 24, 64):
                    rows.append(dict(icc=rho, projects=k, test=label,
                                     iid_cutoff=naive, iid_actual_size=float(null[naive]),
                                     calibrated_cutoff=calibrated, calibrated_size=float(null[calibrated]),
                                     calibrated_power=float(alt[calibrated])))
    return dict(rows=rows, first_80=first)


def leaf_rejections(projects, copies, signal=.5):
    """Two possible graphs per project, copied to different snapshots. Exact over all 399 leaves."""
    x = np.arange(projects+1)
    law = binom.pmf(x, projects, signal)
    out = {}
    for name, factor in (("iid_snapshots", copies), ("whole_project", 1)):
        q = binom.sf(x*factor - 1, projects*factor, .5)
        for gate, alpha in CUTS.items():
            max_ge = int(np.floor(400 * alpha)) - 1
            reject = binom.cdf(max_ge, 399, q)
            out[name + "_" + gate] = float(law @ reject)
    return out


def main():
    demo = [dict(projects=k, copies_per_project=m, probability=p,
                 **leaf_rejections(k, m, p))
            for k in (2, 8, 24, 64) for m in (1, 25) for p in (.5, .625)]
    results = Path("results")
    results.mkdir(exist_ok=True)
    (results / "design.json").write_text(json.dumps(dict(paired=power(), switch_demo=demo),
                                                  indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
