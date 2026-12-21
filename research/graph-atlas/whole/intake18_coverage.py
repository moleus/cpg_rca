"""Where do observations stop reaching a starting method, and which cases survive?"""
from fifteenth_verify import BASE, keyed, write

ROOT = BASE/"eighteenth"


def funnel():
    obs,flags,audit = [keyed(ROOT/(name+".csv")) for name in ("observations","masks","all-audit")]
    lines = keyed(BASE.parents[1]/"results/eighteenth-observations.csv")
    families = keyed(ROOT/"families.csv","prefix")
    exclusions = keyed(BASE.parents[1]/"results/eighteenth-exclusions.csv","prefix")
    assert set(families)==set(exclusions) and len(families)==17
    assert set(obs)==set(lines)==set(flags)==set(audit) and len(obs)==35
    for (prefix,),r in families.items():
        x = exclusions[prefix,]
        assert x["accepted"]==r["production_change"] and x["with_logs"]==r["with_logs"]
        assert sum(int(x[c]) for c in ("no_match","several","early","accepted","no_java",
                                             "excluded_paths","additions_deletions"))==int(x["with_logs"])
        assert int(r["production_change"])==sum(k.split("-")[0]==prefix for k in flags)
    for family in ("separate","related","disjoint"):
        projects = [r for r in families.values() if family=="disjoint" or r["family"]==family]
        common = {c:sum(int(r[c]) for r in projects) for c in
                  ("issues","with_logs","unique_link_with_logs","chronological","production_change")}
        for subset in ("all","one_line","multiple","no_method","stack_only","logger_only","both","primary"):
            keep = []
            for k,r in obs.items():
                if family!="disjoint" and flags[k]["family"]!=family:
                    continue
                count = int(r["recognized"])
                a,b = int(r["anchors"]),int(r["stack"])
                if {"all":True,"one_line":count==1,"multiple":count>1,
                    "no_method":not (a or b),"stack_only":b and not a,
                    "logger_only":a and not b,"both":a and b,"primary":int(flags[k]["primary"])}[subset]:
                    keep.append(k)
            if subset=="all":
                assert len(keep)==common["production_change"]
            counts = {c:sum(int(obs[k][c]) for k in keep) for c in (
                      "recognized","level_lines","frames","elisions","anchors","stack","raw_positions",
                      "chars_removed","limited_anchors","limited_stack")}
            available = {c+"_reports":sum(int(obs[k][c])>0 for k in keep) for c in (
                         "anchors","stack","frames","raw_positions","elisions","limited_anchors","limited_stack")}
            gates = {c:sum(int(audit[k][c])>0 for k in keep) for c in
                     ("gold","mapped","retrieved","strict","strict6","primary","receiver_targets","bothcall_targets")}
            yield dict(family=family,subset=subset,projects=len(projects),
                       **{c:v if subset=="all" else "" for c,v in common.items()},
                       n=len(keep),contributors=len({obs[k]["repo"] for k in keep}),
                       **counts,**available,
                       singletons=sum(int(lines[k]["lines"])==1 for k in keep),
                       distinct_lines=sum(int(lines[k]["distinct_lines"]) for k in keep),
                       without_root=sum(not int(obs[k]["anchors"]) and not int(obs[k]["stack"]) for k in keep),
                       no_location=sum(not any(int(obs[k][c]) for c in ("anchors","stack","raw_positions")) for k in keep),
                       scope_remote=sum(audit[k]["scope"]=="remote" for k in keep),
                       scope_unresolved=sum(audit[k]["scope"]=="unresolved" for k in keep),**gates)


if __name__=="__main__":
    assert __debug__
    write(ROOT/"coverage.csv",list(funnel()))
