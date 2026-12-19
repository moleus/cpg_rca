from .sequence import summarize
from .report import by_key, read


def ledger(seventh=False):
    frames = by_key("raw-frames")
    history = []
    for r in read("through-five"):
        observed = frames[r["issue"]]
        assert int(observed["historical"])
        if int(observed["frame_method"]):
            continue
        row = {
            k: int(v)
            if k in ("outside", "retrieved", "complete", "hit", "substantive")
            else v
            for k, v in r.items()
        }
        row["outside"] = int(not int(observed["frame_file"]) and row["outside"])
        history.append(row)
    seen = {r["repo"] for r in history}
    for r in read("carriers-audit"):
        assert r["repo"] not in seen
        if int(r["clean"]):
            history.append(
                dict(
                    issue=r["issue"],
                    repo=r["repo"],
                    dataset="sixth",
                    model="light",
                    hypothesis=r["hypothesis"],
                    outside=int(r["outside"]),
                    retrieved=int(r["retrieved"]),
                    complete=int(r["complete"]),
                    hit=int(r["light"]),
                    substantive=int(r["substantive"]),
                )
            )
    if seventh:
        seen.update(r["repo"] for r in history)
        for r in read("scenarios-audit"):
            assert r["repo"] not in seen
            if int(r["clean"]):
                history.append(
                    dict(
                        issue=r["issue"],
                        repo=r["repo"],
                        dataset="seventh",
                        model="upstream",
                        hypothesis=r["hypothesis"],
                        outside=int(r["outside"]),
                        retrieved=int(r["retrieved"]),
                        complete=int(r["complete"]),
                        hit=int(r["upstream"]),
                        substantive=int(r["substantive"]),
                    )
                )
    summarize("through-seven" if seventh else "through-six", history)


if __name__ == "__main__":
    ledger()
