"""Small rollups across both observations, retaining every intake and primary case."""
import sys
from pathlib import Path
from fifteenth_verify import BASE, keyed, write

ROOT = BASE/"seventeenth"
FIELDS = """parsed declarations boundMethods nodes edges syntax diagnostics
sourceInvocations siteSource siteOther siteUncertain unvisitedSites boundAccess unboundAccess
unattributedVariable unattributedInitializer fromInitializer fromOuter fromLhs rescuedInMethod
recoveredNew recoveredInvocation recoveredSource recoveredOther recoveredUncertain stillAttached detached
decl_local decl_parameter decl_instance decl_static anchors logMethods logs stack frameMethods frameCalls
lines logOwners logWithoutCall extra_unique extra_ambiguous gold retrieved target_file declared_targets
target_expr ambiguous_targets mapped old_dropped prior added unmatched ambiguous pool
values_targets receiver_targets bothcall_targets deep_values_targets deep_receiver_targets deep_bothcall_targets
raw_exact_targets raw_methods_targets hard_pool hard_targets""".split()


def counts(view, root=ROOT, n=81):
    rows = keyed(root/(view+"-audit.csv"))
    graphs = keyed(root/"graphs.csv","issue","view")
    v = keyed(root/"variable-census/cases.csv","issue","view")
    starts = keyed(root/"root-counts.csv")
    assert set(rows) == set(starts) and len(rows) == n
    assert len(graphs) == len(v) == 2*n
    for k,r in rows.items():
        ref = starts[k]
        g = graphs[k,view]
        assert int(r["built"]) == 1
        assert int(r["pool"]) == int(r["prior"])+int(r["added"])
        assert int(r["sourceInvocations"]) == sum(int(r[f]) for f in (
            "siteSource","siteOther","siteUncertain","unvisitedSites"))
        assert r["anchors"] == g["anchors"] and r["stack"] == g["stack"]
        for name,field,cap in (("logger","anchors",6),("stack","stack",10),("frames","lines",0)):
            orig = int(ref[name])
            assert int(r[field]) == (min(cap,orig) if view == "prior" else orig)
            r["available_"+name] = orig
        for f,value in v[k,view].items():
            if f.startswith("var"):
                r[f] = int(value)
                assert int(g.get(f,"") or 0) == int(value)
        for f,value in g.items():
            if f.startswith("edge_") or f in ("invocations","methodEdges","sourceCalls","uncertainCalls"):
                r[f] = int(value or 0)
        r["without_identity"] = int(r["declarations"])-int(r["boundMethods"])
        r["var_unmapped"] = r["varSyntax"]-sum(r["var_"+name+"_mapped"] for name in ("local","parameter","field"))
        r["expanded_candidates"] = int(r["pool"])-int(r["old_pool"])
        r["has_both"] = int(bool(int(r["logMethods"])) and bool(int(r["frameMethods"])))
        r["has_neither"] = int(not int(r["logMethods"]) and not int(r["frameMethods"]))
        r["all_keys_mapped"] = int(int(r["gold"])>0 and r["gold"]==r["mapped"])
        r["any_hits_with_path"] = int(0<int(r["initialized"])<=10 and int(r["receiver_targets"])>0)
        r["ranked_without_path"] = int(0<int(r["initialized"])<=10 and int(r["receiver_targets"])==0)
        r["only_unbounded"] = int(int(r["deep_receiver_targets"])>0 and int(r["receiver_targets"])==0)
        for m in ("initialized","supplied","hard"):
            r["hit_"+m] = int(0<int(r[m])<=10)
    additions = set().union(*(set(row) for row in rows.values()))-set(FIELDS)
    measures = sorted(set(FIELDS) | {k for k in additions if k.startswith(
        ("var","edge_","available_","has_","hit_"))} | {
        "without_identity","expanded_candidates","all_keys_mapped","any_hits_with_path",
        "ranked_without_path","only_unbounded","invocations","methodEdges","sourceCalls","uncertainCalls"})
    for group in ("intake","clean","primary","unique","outside"):
        part = [r for r in rows.values() if group == "intake" or
                (int(r[group]) and (group!="outside" or int(r["primary"])))]
        for name in measures:
            vals = [int(r.get(name,0)) for r in part]
            yield dict(view=view,group=group,reports=len(vals),measure=name,
                       total=sum(vals),positive=sum(x>0 for x in vals),zero=vals.count(0))


if __name__ == "__main__":
    assert __debug__
    output = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/"coverage.csv"
    data = [row for view in ("prior","all") for row in counts(view)]
    write(output,data)
    print("verified",len(data),"coverage totals")
