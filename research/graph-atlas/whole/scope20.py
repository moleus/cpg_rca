"""Recompute the original enclosing-inclusive eligibility where a label changes."""
import os
import sys
from atlas.ninth import pairs, dest, wave, write_csv
from atlas.variable_inputs import artifact


def label_scope(targets,anchors,adjacent):
    if not targets:
        return "unmapped"
    if not anchors:
        return "unresolved"
    if targets.intersection(anchors):
        return "logger"
    files=lambda group:{x.rsplit(":",1)[0] for x in group}
    if files(anchors)&files(targets):
        return "same_file"
    return "adjacent" if targets&adjacent else "remote"


def review(repo):
    assert __debug__ and wave in ("twentieth","twentyfirst") and (dest/"replay.commit").read_text().strip()==sys.argv[3]
    assert repo in {r["repo"] for r in pairs.values()}
    rows=[]
    graph=None
    for k,p in pairs.items():
        if p["repo"]!=repo:
            continue
        r=artifact(p,"remote")
        direct=set(r["gold"])
        excluded=set(r["enclosing_only"])
        assert not direct.intersection(excluded)
        old=direct|excluded
        scope=r["scope"]
        if excluded:
            from atlas.typed import base, tree, sg
            from atlas.diagnose import expand
            from atlas.remote import external_gold
            if graph is None:
                os.chdir(base)
                graph=sg.Net(repo)
                graph.state_cache={}
            graph.update(tree(p["parent"]))
            assert external_gold(p,graph)==(direct,excluded)
            neighbors=expand(graph,r["anchors"],False)
            adjacent={x for x in neighbors if len(neighbors[x][0])==2}
            assert label_scope(direct,r["anchors"],adjacent)==scope
            scope=label_scope(old,r["anchors"],adjacent)
        producer=artifact(p,"producer")
        frames=set(artifact(p,"carriers")["frames"])
        strict=scope=="remote" and not any(producer["values"][t][0]>0 for t in old&producer["values"].keys())
        rows.append(dict(issue=k,repo=repo,direct=len(direct),enclosing_only=len(excluded),
                         old_scope=scope,old_strict=int(strict),old_frame=int(bool(old&frames))))
    (dest/"sensitivity").mkdir(exist_ok=True)
    write_csv(dest/"sensitivity"/(repo+".csv"),rows)


if __name__=="__main__":
    review(sys.argv[2])
