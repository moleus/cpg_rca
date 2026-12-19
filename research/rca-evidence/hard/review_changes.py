"""Audit all and only the Top-10 changes. Bounds on credit, not a population-wide relabel."""

from common_h import indexed, read, write
from ledger import hit
from analysis import cases, pair


def run():
    data = [r for r in cases() if r["cohort"] == "hard"]
    reviews = indexed(read("decisions_review.csv"))
    mismatches = {r["issue"] for r in data if hit(r, "lex_w") != hit(r, "graph_w")}
    assert set(reviews) == mismatches
    other = indexed(read("intake_review.csv"))
    assert set(other) == {
        r["issue"] for r in data if hit(r, "add_jvm") != hit(r, "diag")
    }
    rows = []
    for r in data:
        k = r["issue"]
        if k not in reviews:
            continue
        side = hit(r, "graph_w") - hit(r, "lex_w")
        same = sum(
            side == hit(r, q + "_walk") - hit(r, q + "_fake")
            for q in ["joint", "hive", "hadoop"]
        )
        rows.append(
            dict(
                **reviews[k],
                repo=r["repo"],
                lex_w=r["lex_w"],
                graph_w=r["graph_w"],
                effect=side,
                also_walk_vs_fake=same,
                no_token=r["no_token"],
                hard_clean=r["hard_clean"],
                unmodified=r["unmodified"],
                fix_url=r["fix_url"],
            )
        )
    assert len(rows) == 36 and len(other) == 28
    assert {r["issue"] for r in rows if r["also_walk_vs_fake"] == 3} == {
        "HDDS-3067",
        "HDDS-14061",
    }
    write("discordant.csv", rows)
    tests = []
    for key, keep in [
        ("all", lambda r: True),
        (
            "sensitivity_no_diagnostics_or_rename",
            lambda r: (
                reviews.get(r["issue"], {}).get("kind") not in ("diagnostic", "rename")
            ),
        ),
        (
            "sensitivity_no_diagnostics_rename_build_test",
            lambda r: (
                reviews.get(r["issue"], {}).get("kind")
                not in ("diagnostic", "rename", "build", "test_context")
            ),
        ),
        ("without_any_logging_line", lambda r: "logging" not in r["patch_tags"]),
        (
            "untouched_no_keyword_no_frame_no_log_edit",
            lambda r: (
                "logging" not in r["patch_tags"]
                and all(int(r[z]) for z in ["unmodified", "no_token", "hard_clean"])
            ),
        ),
    ]:
        tests.append(
            dict(
                subset=key,
                **pair([r for r in data if keep(r)], "lex_w", "graph_w", True),
            )
        )
    write("credit.csv", tests)


if __name__ == "__main__":
    run()
