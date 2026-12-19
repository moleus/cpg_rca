"""Public metadata only. Distinguish the logged cohort, audit coverage and excluded frames."""

import csv, gzip, hashlib
from common import ROOT, DEEP, LAB, read, write


def inventory():
    with gzip.open(ROOT / "jira/inventory.csv.gz", "rt") as f:
        return {r["issue"]: r for r in csv.DictReader(f)}


def extra(k, repo, fix, parent, fields, n, events, source):
    return dict(
        issue=k,
        repo=repo,
        log_lines=events,
        files=n,
        parent=parent,
        fix=fix,
        fields_sha256=fields,
        sample="",
        source=source,
        issue_url="https://issues.apache.org/jira/browse/" + k,
        fix_url="https://github.com/apache/" + repo + "/commit/" + fix,
    )


def generate():
    data = read(DEEP / "catalog.csv")
    quality = inventory()
    names = {r["issue"]: r for r in read(ROOT / "jira/frame_names.csv")}
    assert len(quality) == 34683
    path = ROOT / "atlas_next.csv"
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "964307ea06e55826ed6ee39a5c392d07e3276e63b14971ce7ccdcd33143a8c67"
    )
    other = read(path)
    assert len(other) == 374 and not {r["repo"] for r in data} & {
        r["repo"] for r in other
    }
    versions = lambda rows: {r[t] for r in rows for t in ["parent", "fix"]}
    assert not versions(data) & versions(other)
    for r in other:
        assert r["strict"] == "1" and int(r["logs"])
        data.append(
            extra(
                r["issue"],
                r["repo"],
                r["fix"],
                r["parent"],
                r["fields_sha256"],
                r["files"],
                r["logs"],
                "atlas_next",
            )
        )
    assert (
        len(data)
        == len({r["issue"] for r in data})
        == len({r["fix"] for r in data})
        == 5165
    )

    def add(r):
        k = r["issue"]
        x = quality.get(k, {})
        if x:
            assert int(r["log_lines"]) == int(x["events"])
        return dict(
            **r,
            audited=int(bool(x)),
            **{
                tag: x.get(tag, "")
                for tag in "frames throw_lines causes clipped unique gap omit".split()
            },
            frame_basename_overlap=names.get(k, {}).get("frame_match", ""),
        )

    tagged = [add(r) for r in data]
    write(ROOT / "catalog.csv", sorted(tagged, key=lambda r: r["issue"]))
    excluded = {
        k for k, x in quality.items() if not int(x["events"]) and int(x["frames"])
    }
    assert len(excluded) == 3676 and not excluded & {r["issue"] for r in data}
    missed = []
    for p, label in [
        (LAB / "apache", "apache"),
        (LAB / "apache/validation", "validation"),
        (DEEP / "fresh", "fresh"),
    ]:
        issues = {r["issue"]: r for r in read(p / "issues.csv")}
        for r in read(p / "links.csv"):
            k = r["issue"]
            if r["strict"] == "1" and k in excluded:
                missed.append(
                    add(
                        extra(
                            k,
                            r["repo"],
                            r["fix"],
                            r["parent"],
                            issues[k]["fields_sha256"],
                            r["java_m"],
                            0,
                            label,
                        )
                    )
                )
    assert {r["issue"] for r in missed} == excluded
    write(ROOT / "excluded_frames.csv", sorted(missed, key=lambda r: r["issue"]))
    print(
        "Ordinary logs",
        len(data),
        "repos",
        len({r["repo"] for r in data}),
        "audited",
        sum(r["audited"] for r in tagged),
        "excluded with frames",
        len(missed),
    )


if __name__ == "__main__":
    generate()
