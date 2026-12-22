"""Cross-tabulate paths with previously sealed hits at report and exact method level."""
from collections import defaultdict
from whole import offline20 as off
from whole.path_controls20 import save


def classify(gold,top,reachable,has_root):
    assert top<=gold and reachable<=gold and (has_root or not reachable)
    if not gold:
        return "no_label"
    if not has_root:
        return "no_root"
    if not reachable:
        return "no_path"
    if not top:
        return "only_path"
    return "same_edit" if reachable&top else "different_edits"


def run():
    assert __debug__
    context=off.keys("context/cases")
    cases=off.keys("evaluation/cases")
    gold=defaultdict(dict)
    for r in off.table("evaluation/edits"):
        gold[r["issue"]][r["id"]]=r
    src=off.table("context/edits")
    paths={(r["issue"],r["id"]):r for r in src}
    assert len(paths)==len(src)==111 and len(cases)==len(context)==39
    detail=[]
    for key,c in cases.items():
        labels=set(gold[key])
        assert len(labels)==int(c["mapped"])==int(c["gold"])
        for model in ("registered","distant"):
            hit={i for i in labels if 0<int(gold[key][i][model])<=10}
            assert bool(hit)==bool(int(c[model+"_hit"]))
            for view in off.VIEWS:
                root=int(context[key][view+"_root"])
                reach={i for i in labels if int(paths[key,i][view])>0}
                assert len(reach)==int(context[key][view+"_labels"])
                kind=classify(labels,hit,reach,root)
                detail.append(dict(issue=key,repo=c["repo"],audited=c["audited"],panel=c["panel"],
                                   model=model,view=view,stage=kind,gold=len(labels),hit=int(bool(hit)),
                                   root=root,path=int(bool(reach)),same=int(bool(hit&reach)),
                                   top_labels=len(hit),path_labels=len(reach),same_labels=len(hit&reach)))
    totals=[]
    for group in ("all","audited","panel"):
        for model in ("registered","distant"):
            for view in off.VIEWS:
                rows=[r for r in detail if r["model"]==model and r["view"]==view and
                      (group=="all" or int(r[group]))]
                for stage in ("all","no_label","no_root","no_path","only_path","different_edits","same_edit"):
                    s=[r for r in rows if stage=="all" or r["stage"]==stage]
                    totals.append(dict(group=group,model=model,view=view,stage=stage,n=len(s),
                        hit=sum(r["hit"] for r in s),path=sum(r["path"] for r in s),
                        same_report=sum(r["path"]*r["hit"] for r in s),same_method=sum(r["same"] for r in s),
                        visible_edits=sum(r["path_labels"] for r in s),hit_edits=sum(r["top_labels"] for r in s),
                        both_edits=sum(r["same_labels"] for r in s)))
    save("overlap.csv",detail)
    save("overlap-summary.csv",totals)
    print("verified",len(detail),"joins at report and method level")


if __name__=="__main__":
    run()
