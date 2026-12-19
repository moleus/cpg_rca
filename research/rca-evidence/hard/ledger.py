"""One case per row. Every audit-only label is joined after ranks are frozen."""

from common_h import indexed, read, table, write, all_rows


def hit(r, k, n=10):
    return int(0 < int(r[k]) <= n)


def pct(a, b):
    return round(int(a) * 100 / int(b), 3) if int(b) else ""


def labels():
    cases = indexed(all_rows())
    sig = indexed(read("signals.csv"))
    diff = indexed(read("patches.csv"))
    peer = indexed(read("atlas.csv"))
    assert set(sig) == set(cases) == set(diff) | set(peer) and not set(diff) & set(peer)
    ranks = indexed(read("ranks.csv"))
    inv = indexed(read("inventory.csv"))
    retrieval = indexed(read("retrieval.csv"))
    truth = indexed(read("exposure.csv"))
    cov = indexed(read("coverage/issues.csv"))
    b = indexed(table("boundaries.csv"))
    time = indexed(table("chronology.csv"))
    assert all(set(ranks) == set(t) for t in (inv, retrieval, truth, cov, b, time))
    out = []
    for k, item in sorted(cases.items()):
        s = sig[k]
        repo = item["repo"]
        section = (
            "scored"
            if k in ranks
            else "frames_only"
            if not int(s["events"])
            else "atlas"
            if k in peer
            else "outside_sample"
        )
        row = dict(
            issue=k,
            repo=repo,
            section=section,
            split=ranks[k]["split"] if k in ranks else "",
            signal=s["signal"],
            symptom=s["symptom"],
            symptoms=s["symptoms"],
            events=s["events"],
            frames=s["frames"],
            throw_lines=s["throw_lines"],
            causes=s["causes"],
            timed=s["timed"],
            build_like=s["build_like"],
            clipped=s["clipped"],
            request_hint=s["request_hint"],
            cut_hint=int(any(int(s[z]) for z in ["gap", "more", "omit", "clipped"])),
            patch_files=item["files"],
            patch_kind=diff[k]["patch_kind"] if k in diff else "",
            patch_tags=diff[k]["delta"] if k in diff else "",
            patch_signal=diff[k]["evidence"] if k in diff else "",
            peer_tags=peer[k]["peer_tags"] if k in peer else "",
            peer_hypothesis=peer[k]["peer_hypothesis"] if k in peer else "",
            parent=item["parent"],
            fix=item["fix"],
            issue_url="https://issues.apache.org/jira/browse/" + k,
            fix_url="https://github.com/apache/" + repo + "/commit/" + item["fix"],
        )
        if k not in ranks:
            out.append(row)
            continue
        r = ranks[k]
        c = cov[k]
        v = inv[k]
        t = retrieval[k]
        a = truth[k]
        h = time[k]
        assert (
            int(s["events"]) == int(c["events"]) and t["targets"] == b[k]["noncomment"]
        )
        assert (
            t["in_stack"] == a["code_stack"] and t["in_logger"] == a["code_logger"]
        ), (k, t, a)
        assert v["universe"] == c["bodies"], (k, v["universe"], c["bodies"])
        assert t["pool"] == v["pool"]
        has_site = int(c["sites"]) > 0
        has_frame = int(v["matched_stack"]) > 0
        source = (
            "both"
            if has_site and has_frame
            else "log"
            if has_site
            else "stack"
            if has_frame
            else "neither"
        )
        hard = t["cohort"] == "hard"
        adjacent = bool(int(t["in_edge"]))
        same_file = any(int(a[tag]) for tag in ["log_file", "frame_file"])
        distance = (
            "same_file"
            if same_file
            else "adjacent"
            if adjacent
            else "unlinked"
            if source == "neither"
            else "indirect"
        )
        failure = (
            t["cohort"]
            if not hard
            else "pool_miss"
            if not int(t["covered"])
            else "hit"
            if hit(r, "full")
            else "late_11_30"
            if hit(r, "full", 30)
            else "late_31_plus"
        )
        row.update(
            cohort=t["cohort"],
            stage=failure,
            binding=source,
            distance=distance if hard else "",
            strict=int(hard and distance == "indirect"),
            text_miss=int(hard and not hit(r, "diag")),
            no_token=int(hard and not int(a["mentioned"])),
            unmodified=int(h["status"] == "verified" and h["edits"] == "0"),
            history=h["status"],
            edits=h["edits"],
            at_open=h["original"],
            targets=t["targets"],
            mapped_files=b[k]["mapped_files"],
            parse_errors=b[k]["parse_errors"],
            log_group=a["log_group"],
            template_group=a["template_group"],
            **{
                z: c[z]
                for z in "java files parsed_clean bodies calls arguments typed_body resolved matched_events routed_events single_events sites flow_sites typed_flow_sites flow_points flow_resolved actual_indexed actual_resolved code_connected".split()
            },
            parsed_pct=pct(c["parsed_clean"], c["files"]),
            call_resolution_pct=pct(c["resolved"], c["calls"]),
            typed_body_pct=pct(c["typed_body"], c["calls"]),
            event_resolution_pct=pct(c["routed_events"], c["events"]),
            **{z: v[z] for z in "matched_stack matched_line adjacent pool".split()},
            **{
                z: t[z]
                for z in "covered can_text_only can_with_sites can_with_edges in_via_flow in_field in_named_stack in_via_logger".split()
            },
            **{
                z: v
                for z, v in r.items()
                if z not in ["issue", "split", "repo", "frames", "calls"]
            },
            frame_rank=r["frames"],
            calls_rank=r["calls"],
        )
        out.append(row)
    keys = max(out, key=len).keys()
    assert all(set(r) <= set(keys) for r in out)
    write("ledger.csv", [{z: r.get(z, "") for z in keys} for r in out])


if __name__ == "__main__":
    labels()
