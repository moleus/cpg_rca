from .carrier_report import audit
from .sequence import summarize
from .report import read


def history():
    data = []
    for r in read("through-seven"):
        data.append(
            {
                k: int(v)
                if k in ("outside", "retrieved", "complete", "hit", "substantive")
                else v
                for k, v in r.items()
            }
        )
    seen = {r["repo"] for r in data}
    for r in read("receivers-audit"):
        assert r["repo"] not in seen
        if int(r["clean"]):
            data.append(
                dict(
                    issue=r["issue"],
                    repo=r["repo"],
                    dataset="eighth",
                    model="initialized",
                    hypothesis=r["hypothesis"],
                    outside=int(r["outside"]),
                    retrieved=int(r["retrieved"]),
                    complete=int(r["complete"]),
                    hit=int(r["initialized"]),
                    substantive=int(r["substantive"]),
                )
            )
    summarize("through-eight", data)


if __name__ == "__main__":
    audit(receivers=True)
    history()
