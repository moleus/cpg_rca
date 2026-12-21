"""Generate alternate method roots from excerpts, retaining no message text."""

import gzip
import json
import os
import sys

from .fresh import build
from .ninth import descriptions, dest, pairs, repos, save_json, wave

VIEWS = ("first", "short", "no_stack", "no_log")


def project(repo):
    from .diagnose import anchors, frame, frames
    from .typed import base, sg, tree

    assert __debug__ and wave in ("sixteenth", "seventeenth") and repo in repos
    fields = descriptions()
    os.chdir(base)
    graph = sg.Net(repo)
    for k, pair in pairs.items():
        if pair["repo"] != repo:
            continue
        graph.update(tree(pair["parent"]))
        saved = json.loads(gzip.decompress((dest / "roots" / (k + ".gz")).read_bytes()))
        text = fields[k]
        logs = list(build.lines(text))
        trace = [m[0] for m in frame.finditer(text)]
        assert logs and anchors(graph, logs, None) == saved["anchors"]
        assert frames(graph, text) == saved["stack"]
        clipped = [x[:128] for x in logs if list(build.lines(x[:128]))]
        for view, lines, count in [
            ("first", logs[:1], 1),
            ("short", clipped, 5),
            ("no_stack", logs, 0),
            ("no_log", [], len(trace)),
        ]:
            starts = {
                "anchors": anchors(graph, lines, None),
                "stack": frames(graph, "\n".join(trace[:count])),
                "lines": saved["lines"],
            }
            assert set(starts["stack"]) <= set(saved["stack"])
            if view == "no_log":
                assert not starts["anchors"] and starts["stack"] == saved["stack"]
            if view == "no_stack":
                assert not starts["stack"] and starts["anchors"] == saved["anchors"]
            save_json(dest / "excerpt" / view / (k + ".gz"), starts)


if __name__ == "__main__":
    project(sys.argv[2])
