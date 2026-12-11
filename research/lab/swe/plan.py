"""Read research/lab/swe/RUN (key=value lines) and print the job matrix for the workflow."""
import json
import sys

REPOS = ["astropy/astropy", "django/django", "matplotlib/matplotlib", "mwaskom/seaborn", "pallets/flask", "psf/requests",
         "pydata/xarray", "pylint-dev/pylint", "pytest-dev/pytest", "scikit-learn/scikit-learn", "sphinx-doc/sphinx",
         "sympy/sympy"]


def main():
    cfg = {"datasets": "lite", "max": "0", "budget": "33", "repos": ""}
    for line in open("research/lab/swe/RUN"):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip()
    repos = [r for r in cfg["repos"].split(",") if r] or REPOS
    jobs = [{"dataset": d, "repo": r, "max": int(cfg["max"]), "budget": float(cfg["budget"])}
            for d in cfg["datasets"].split(",") for r in repos]
    print("matrix=" + json.dumps({"include": jobs}))
    print("datasets=" + cfg["datasets"], file=sys.stdout)


if __name__ == "__main__":
    main()
