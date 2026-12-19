import sys, subprocess, json, re
from .data import queries, root
from .report import by_key
from build import lines


def show(k, p, r, q, pr):
    desc = q[k]["description"] or ""
    git = ["git", "-C", str(root / (p + ".git"))]
    diff = subprocess.check_output(
        git + ["diff", "-U1", r["parent"], r["fix"], "--", "*.java"],
        text=True,
        errors="replace",
    )
    edits = []
    keep = False
    for line in diff.splitlines():
        if line.startswith("diff --git"):
            keep = any(t[0] in line for t in pr["gold"])
        elif (
            keep and line.startswith(("+", "-")) and not line.startswith(("+++", "---"))
        ):
            edits.append(line.strip()[:160])
    print(k, q[k]["summary"])
    print(re.sub(r"\s+", " ", desc)[:480])
    print("LOG", *[x[:150] for x in list(lines(desc))[:2]])
    print("TARGET", [(x[0].split("/")[-1], x[-1]) for x in pr["gold"][:8]])
    print("\n".join(edits[:14]))


if __name__ == "__main__":
    q = queries()
    for p in ["zookeeper", "flink", "kafka"]:
        d = by_key(p)
        for x in open("results/" + p + ".jsonl"):
            pr = json.loads(x)
            k = pr["issue"]
            if k in sys.argv[2:]:
                show(k, p, d[k], q, pr)
