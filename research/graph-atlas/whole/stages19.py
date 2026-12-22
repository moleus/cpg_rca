"""Audit upstream losses independently by project family and observation view."""
import csv
from pathlib import Path
import sys

KEYS="""built parsed syntax diagnostics declarations boundMethods nodes edges
decl_local decl_parameter decl_instance decl_static boundAccess unboundAccess
sourceInvocations siteSource siteOther siteUncertain unvisitedSites
anchors logMethods logs stack frameMethods frameCalls lines extra_unique extra_ambiguous logInfoCalls
logOwners logWithoutCall unattributedVariable unattributedInitializer fromInitializer fromOuter
fromLhs rescuedInMethod recoveredNew recoveredInvocation recoveredSource recoveredOther
recoveredUncertain stillAttached detached gold old_pool retrieved old_dropped target_file declared_targets
target_expr ambiguous_targets prior added unmatched ambiguous pool mapped store argument literal
log_targets values_targets receiver_targets wide_targets exact_targets calls_targets backcall_targets
bothcall_targets deep_values_targets deep_receiver_targets deep_bothcall_targets
raw_exact_targets raw_methods_targets prod_walk_targets hard_pool hard_targets""".split()
VAR="initialized distance stored supplied constant combined hard".split()
FAMILIES=("separate","related","legacy")
ROOT=Path("whole/results/nineteenth")


def index(path,*columns):
    with (ROOT/(path+".csv")).open() as f:
        rows=list(csv.DictReader(f))
    out={tuple(r[c] for c in columns) if columns else r["issue"]:r for r in rows}
    assert len(out)==len(rows)
    return out


def count(r,c):
    return int(r[c] or 0)


def hit(r,c):
    return int(0<count(r,c)<=10)


def aggregate(rows,view,variables,graphs):
    keys=sorted(k for k in next(iter(variables.values())) if k.startswith("var"))
    stats=dict(reports=len(rows),repos=len({r["repo"] for r in rows}),failures=sum(not int(r["built"]) for r in rows))
    for k in KEYS:
        stats[k]=sum(count(r,k) for r in rows)
    for k in keys:
        stats[k]=sum(count(variables[r["issue"],view],k) for r in rows)
    for k in ("extra_absent","extra_matchedLines","extra_matchedMethods","methodEdges","extra_deep_receiver_roots",
              "extra_deep_bothcall_roots","extra_deep_receiver_nodes","extra_deep_bothcall_nodes"):
        stats[k]=sum(count(graphs[r["issue"],view],k) for r in rows)
    for k in ["gold","mapped","retrieved","declared_targets","target_expr","logs","frameCalls","lines",
              *[k for k in KEYS if k.endswith("_targets")]]:
        stats["any_"+k]=sum(count(r,k)>0 for r in rows)
    for k in VAR:
        valid=[r for r in rows if hit(r,k)]
        stats[k+"_hits"]=len(valid)
        stats[k+"_gains"]=sum(not hit(r,"initialized") for r in valid)
        stats[k+"_losses"]=sum(hit(r,"initialized") and not hit(r,k) for r in rows)
    stats["hard_removes_all"]=sum(count(r,"mapped")>0 and not count(r,"hard_targets") for r in rows)
    stats["hard_removes_hit"]=sum(hit(r,"initialized") and not count(r,"hard_targets") for r in rows)
    for k in ("values","receiver","bothcall"):
        stats[k+"_precap_extra"]=sum(count(r,"deep_"+k+"_targets")-count(r,k+"_targets") for r in rows)
        stats[k+"_precap_extra_cases"]=sum(not count(r,k+"_targets") and count(r,"deep_"+k+"_targets")>0 for r in rows)
    assert stats["sourceInvocations"]==sum(stats[k] for k in ("siteSource","siteOther","siteUncertain","unvisitedSites"))
    assert stats["pool"]==stats["declarations"]+stats["unmatched"]
    assert stats["lines"]==sum(stats[k] for k in ("extra_unique","extra_ambiguous","extra_absent"))
    assert stats["mapped"]<=stats["gold"] and stats["hard_targets"]<=stats["mapped"]
    return stats


def generate():
    mask=index("masks")
    graphs=index("graphs","issue","view")
    variables=index("variable-census/cases","issue","view")
    compiler=index("parser")
    assert len(mask)==70 and len(graphs)==len(variables)==140
    results=[]
    for view in ("prior","all"):
        audit=index(view+"-audit")
        assert audit.keys()==mask.keys()==compiler.keys()
        for family,total,n in zip(FAMILIES,(43410,75791,21168),(45,20,5),strict=True):
            rows=[r for k,r in audit.items() if mask[k]["family"]==family]
            assert len(rows)==n and sum(count(r,"parsed") for r in rows)==total
            primary=[r for r in rows if count(r,"primary")]
            for group,subset in dict(intake=rows,primary=primary,
                    clean=[r for r in rows if count(r,"clean")],
                    secondary=[r for r in rows if count(r,"clean") and not count(r,"primary")],
                    unique=[r for r in primary if count(r,"unique")],
                    outside=[r for r in primary if count(r,"outside")],
                    stock=[r for r in primary if not count(compiler[r["issue"]],"stock_failure")],
                    no_arrow_pair=[r for r in primary if r["issue"] not in ("ARROW-401","ARROW-402")]).items():
                results.append(dict(family=family,group=group,view=view,**aggregate(subset,view,variables,graphs)))
    return results


if __name__=="__main__":
    assert __debug__
    rows=generate()
    writer=csv.DictWriter(sys.stdout,fieldnames=rows[0],lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
