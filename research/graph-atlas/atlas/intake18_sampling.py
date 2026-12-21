"""Count separately matched lines and frames. Do not retain text or method names."""
import csv
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

from .fresh import build
from .ninth import descriptions, dest, pairs, repos, wave, write_csv


def project(repo):
    from .diagnose import anchors, frame, frames
    from .typed import base, sg, tree
    assert repo in repos
    fields = descriptions()
    os.chdir(base)
    graph = sg.Net(repo)
    rows = []
    for key,pair in pairs.items():
        if pair["repo"]!=repo:
            continue
        graph.update(tree(pair["parent"]))
        saved = json.loads(gzip.decompress((dest/"roots"/(key+".gz")).read_bytes()))
        text = fields[key]
        for channel,items in (("anchors",list(build.lines(text))),
                              ("stack",[m[0] for m in frame.finditer(text)])):
            found = set()
            for ordinal,item in enumerate(items,1):
                matched = anchors(graph,[item],None) if channel=="anchors" else frames(graph,item)
                found.update(matched)
                rows.append(dict(issue=key,repo=repo,channel=channel,ordinal=ordinal,matches=len(matched)))
            assert found==set(saved[channel])
    write_csv(dest/("individual-"+repo+".csv"),rows)


if __name__=="__main__":
    assert __debug__ and wave=="eighteenth" and len(pairs)==35
    if len(sys.argv)>2:
        project(sys.argv[2])
    else:
        rows = []
        for repo in repos:
            subprocess.run([sys.executable,"-Bm","atlas.intake18_sampling",sys.argv[1],repo],check=True)
            with (dest/("individual-"+repo+".csv")).open() as f:
                rows.extend(csv.DictReader(f))
            print(repo,len(rows),flush=True)
        assert len(rows)==538 and {r["issue"] for r in rows}==pairs.keys()
        write_csv(Path("whole/results/eighteenth/individual.csv"),rows)
