"""Family-specific attrition. Reconcile totals with the preceding intake's verifier."""
from fifteenth_verify import BASE, keyed, write
from seventeenth_totals import counts, FIELDS

ROOT = BASE/"eighteenth"
FAMILIES = ("separate", "related", "disjoint")
GROUPS = ("intake","clean","primary","unique","outside")


def collect(view):
    old = {(r["group"],r["measure"]):r for r in counts(view,ROOT,35)}
    data = keyed(ROOT/(view+"-audit.csv"))
    starts = keyed(ROOT/"root-counts.csv")
    streams = keyed(ROOT/"streams.csv","issue","view")
    groups = keyed(ROOT/"masks.csv")
    var = keyed(ROOT/"variable-census/cases.csv","issue","view")
    rows = []
    for k,r in data.items():
        g = groups[k]
        stats = {c:int(r[c]) for c in FIELDS}
        stats.update({c:int(v) for c,v in var[k,view].items() if c.startswith("var")})
        assert r["digest"]==streams[k,view]["digest"] and r["manifest"]==streams[k,view]["manifest"]
        assert all(g[c]==r[c] for c in ("primary","unique","outside","strict","clean","gold","retrieved"))
        assert stats["declared_targets"]<=stats["gold"] and stats["target_expr"]<=stats["declared_targets"]
        stats["without_identity"] = stats["declarations"]-stats["boundMethods"]
        stats["var_unmapped"] = stats["varSyntax"]-sum(stats["var_"+name+"_mapped"] for name in ("local","parameter","field"))
        for col,new in (("logger","anchors"),("stack","stack"),("frames","lines")):
            stats["available_"+col] = int(starts[k][col])
            stats["omitted_"+col] = int(starts[k][col])-int(r[new])
        stats["prior_rank_available"] = int(int(r["old_rank"])>0)
        stats["expanded_rank_available"] = int(int(r["initialized"])>0)
        stats["prior_hit"] = int(0<int(r["old_rank"])<=10)
        for arm in ("initialized","supplied","hard"):
            stats["hit_"+arm] = int(0<int(r[arm])<=10)
        for arm in ("supplied","hard"):
            stats[arm+"_gain"] = int(stats["hit_"+arm]>stats["hit_initialized"])
            stats[arm+"_loss"] = int(stats["hit_"+arm]<stats["hit_initialized"])
        stats["mapped_without_hard"] = int(bool(stats["mapped"]) and not stats["hard_targets"])
        stats["no_method_root"] = int(not stats["logMethods"] and not stats["frameMethods"])
        rows.append((g,stats))
    for scope in FAMILIES:
        pool = [(g,s) for g,s in rows if scope=="disjoint" or g["family"]==scope]
        for group in GROUPS:
            show = [s for g,s in pool if group=="intake" or
                    (int(g[group]) and (group!="outside" or int(g["primary"])))]
            for field in sorted(rows[0][1]):
                vals = [r[field] for r in show]
                assert all(x>=0 for x in vals)
                record = dict(family=scope,view=view,group=group,reports=len(vals),measure=field,
                              total=sum(vals),positive=sum(x>0 for x in vals),zero=vals.count(0))
                if scope=="disjoint" and (group,field) in old:
                    assert old[group,field].items()<=record.items()
                yield record


if __name__=="__main__":
    assert __debug__
    totals = [r for view in ("prior","all") for r in collect(view)]
    tab = {(r["view"],r["group"],r["measure"],r["family"]):r for r in totals}
    assert len(tab)==len(totals)
    for (view,group,field,scope),r in tab.items():
        if scope=="disjoint":
            for col in ("reports","total","positive","zero"):
                assert r[col]==sum(tab[view,group,field,f][col] for f in FAMILIES[:2])
    write(ROOT/"family-stages.csv", totals)
    print(len(totals),"stage totals checked")
