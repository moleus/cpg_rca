"""Prior first-parent changes only, strictly before issue creation. No titles or other issues."""

from common_h import table, dbroot, root, tree, by, indexed, HERE, write
from bundle import parts
from model import col
from datetime import datetime
import subprocess, json, gzip, csv, io


def revisions(repo):
    parents = {}
    cmd = [
        "git",
        "-C",
        str(root(repo) / repo),
        "-c",
        "core.quotepath=false",
        "log",
        "--all",
        "--no-renames",
        "--diff-merges=first-parent",
        "--name-only",
        "--format=!%H %P %ct",
    ]
    with subprocess.Popen(cmd, stdout=subprocess.PIPE) as git:
        paths = None
        for line in git.stdout:
            s = line.decode("utf8", "replace").rstrip("\n")
            if s.startswith("!") and len(s) > 41 and s[41] == " ":
                k, *p, t = s[1:].split()
                paths = []
                parents[k] = (p[0] if p else None, int(t), paths)
            elif s.endswith(".java"):
                paths.append(s)
        assert git.wait() == 0
    return parents


def prior(parents, tip, stamp):
    seen = set()
    count = 0
    while tip is not None and count < 300:
        assert tip not in seen
        seen.add(tip)
        ancestor, t, paths = parents[tip]
        if t < stamp:
            count += 1
            if 1 <= len(paths) <= 50:
                yield count, t, paths
        tip = ancestor


def extract():
    rows = []
    summary = []
    for repo, group in by(table("sample.csv"), "repo").items():
        parents = revisions(repo)
        items = indexed(group, "key")
        for k, x in parts(repo):
            c = items[k]
            stamp = int(
                datetime.fromisoformat(
                    json.loads((dbroot(repo) / "edits" / (k + ".json")).read_bytes())[
                        "fields"
                    ]["created"]
                ).timestamp()
            )
            names = {p: i for i, (blob, p) in enumerate(tree(c))}
            selected = set(map(int, x[:, 0]))
            sites = set(x[col(x, "site") > 0, 0])
            stack = set(x[col(x, "frame") > 0, 0])
            lex = set(x[(col(x, "diag") > 0) & (col(x, "diag") <= 10), 0])
            rec = {}
            events = 0
            for n, t, paths in prior(parents, c["parent"], stamp):
                assert t < stamp
                events += 1
                ids = {names[p] for p in paths if p in names}
                for idx in ids & selected:
                    row = rec.setdefault(idx, [0, 0, 0, 0, 0, 0, 0])
                    row[0] += 1
                    row[1] += int(n <= 30)
                    row[2] = row[2] or n
                    row[3] += int(stamp - t <= 30 * 86400)
                    for j, marks in enumerate([sites, stack, lex]):
                        row[j + 4] += int(bool((ids & marks) - {idx}))
            rows.extend([k, i, *z] for i, z in sorted(rec.items()))
            summary.append(
                dict(
                    issue=k,
                    repo=repo,
                    prior_small_commits=events,
                    candidate_files=len(selected),
                    changed_candidates=len(rec),
                )
            )
        print(repo, len(rows), flush=True)
    write("history_inventory.csv", summary)
    with io.TextIOWrapper(
        gzip.GzipFile(filename=str(HERE / "history.csv.gz"), mode="wb", mtime=0)
    ) as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "issue file changes last30 nearest month co_log co_stack co_text".split()
        )
        w.writerows(rows)


if __name__ == "__main__":
    extract()
