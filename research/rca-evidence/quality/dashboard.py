"""Static, offline quality dashboard from only published figures and case IDs."""

import json
from common import read, ROOT, DEEP
from index import inventory


def ranks(r, fields):
    return [int(r[k]) for k in fields.split()]


def index(path, k="issue", **conditions):
    return {
        r[k]: r
        for r in read(ROOT / path)
        if all(r[a] == b for a, b in conditions.items())
    }


def collect():
    inv = inventory()
    names = index("jira/frame_names.csv")
    graph = index("jira/votes.csv", view="diagnostic")
    catalog = index("catalog.csv")
    sites = {
        r["issue"]: r
        for x in ["files_test.csv", "fresh/files_fresh.csv"]
        for r in read(DEEP / x)
    }
    j = []
    for r in read(ROOT / "jira/ranks.csv"):
        key = r["issue"]
        a = inv[key]
        j.append(
            dict(
                k=key,
                p=r["repo"],
                ds=r["split"],
                fix=catalog[key]["fix"],
                c=[
                    *ranks(a, "events frame_lines throw_lines clipped"),
                    int(names.get(key, {}).get("frame_match", 0)),
                    int(sites[key]["sites"]),
                ],
                x=ranks(
                    r,
                    "first selected uncapped expanded plus_throw frame_files plus_frame minimal diagnostic sham",
                )
                + ranks(graph[key], "anchor caller flow nearest"),
            )
        )
    f = []
    for r in read(ROOT / "attachments/ranks.csv"):
        k = r["issue"]
        f.append(
            dict(
                k=k,
                p=r["repo"],
                ds=r["split"],
                fix=catalog[k]["fix"],
                c=ranks(
                    r, "base_lines extracted shared additional log_lines early_lines"
                ),
                x=ranks(
                    r,
                    "original attached_only combined near2 near10 strict_ext within_day",
                ),
            )
        )
    trg = index("rpc/service.csv", "case", target="1")
    live = index("rpc/rpc_loss.csv", "case", mode="actual")
    first = index("rpc/rpc_loss.csv", "case", mode="single")
    comp = index("rpc/rpc_loss.csv", "case", mode="limit64")
    windows = index("rpc/windows.csv", "case")
    dropped = index("rpc/collisions.csv", "case")
    services = []
    obs = []
    for r in read(ROOT / "rpc/loss.csv"):
        k = r["case"]
        meta = dict(
            k=k,
            p=r["dataset"],
            ds=r["service"],
            c=ranks(trg[k], "pre post spans_pre spans_post has_file with_trace")
            + ranks(windows[k], "whole_target max_empty"),
        )
        services.append(
            dict(
                **meta,
                x=ranks(
                    r,
                    "actual single first_line limit64 limit128 limit512 limit2000 no_pre remove60 symmetric60 error_only drop_blank",
                )
                + ranks(windows[k], "balanced wide whole")
                + ranks(dropped[k], "collapsed"),
            )
        )
        if k in live:
            obs.append(
                dict(
                    **meta,
                    x=[
                        v
                        for source in (live, first, comp)
                        for v in ranks(source[k], "logs proto scope")
                    ],
                )
            )
    assert [len(x) for x in (j, f, services, obs)] == [2060, 69, 360, 120]
    return dict(j=j, f=f, r=services, o=obs)


if __name__ == "__main__":
    data = collect()
    content = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    html = (ROOT / "quality.html.in").read_text().replace("/*DATA*/", content)
    (ROOT / "quality.html").write_text(html)
