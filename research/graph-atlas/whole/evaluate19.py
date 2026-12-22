"""Join only replayed, prepublished, all-candidate rankings to the edit labels."""
import csv
import gzip
import lzma
from collections import Counter, defaultdict
from itertools import groupby
import numpy as np
from whole.choice import HEADER, labels_for, place, worst, tsv
from whole.fourteenth_tables import sign
from whole.predict19 import MODELS, ROOT, REPLAY
from whole.mass19 import read, digest, save, row_hash, dest

OUT=ROOT/"evaluation"
PRIMARY="mass_agreement"
BASELINE="registered"
FAMILIES=("separate","related","legacy")


def indexed(name,*fields):
    rows=read(ROOT/(name+".csv"))
    result={tuple(r[c] for c in fields) if fields else r["issue"]:r for r in rows}
    assert len(result)==len(rows)
    return result


def z_values(path,ids,graph):
    assert digest(path.read_bytes())==graph["sha256"]
    found={}
    cols=None
    n=prev=0
    with gzip.open(path,"rb") as f:
        for line in f:
            if line.startswith(b"R\t"):
                n+=1
                assert int(line.split(b"\t",2)[1])==n
            elif line.startswith(b"Z\t"):
                _,i,*row=line.decode().rstrip("\n").split("\t")
                if i=="0":
                    assert cols is None
                    cols=row
                    continue
                assert cols and prev<int(i)<=int(graph["methods"])
                prev=int(i)
                if i in ids:
                    found[i]=dict(zip(cols,map(int,row),strict=True))
    assert n==int(graph["methods"]) and cols and line==b"D\t"+graph["digest"].encode()+b"\n"
    assert all(1<=int(i)<=n for i in ids)
    # Omitted Z rows have no positive path under any Extra walk.
    return {i:found.get(i,dict.fromkeys(cols,-1)) for i in ids}


def depth(v):
    return min((d for d in v if d>=0),default=-1)


def grade(key,rows,labels,pred,receipts,audit,mask,g):
    names=[r[2] for r in rows]
    y=labels_for(names,labels)
    assert len(rows)==int(audit["pool"]) and int(y.sum())==int(audit["mapped"])
    assert len(labels)==int(audit["gold"]) and audit["built"]=="1"
    edits={i:dict(issue=key,id=rows[i][1],role=int(rows[i][15])) for i in np.flatnonzero(y)}
    actual={r["id"] for r in edits.values() if r["id"].isdigit()}
    assert len(actual)==int(audit["declared_targets"])
    paths=z_values(dest/"graphs-all"/(key+".all.tsv.gz"),actual,g)
    extra=("deep_bothcall","deep_receiver","first_both","first_frame","first_log","stack_only")
    for i,r in edits.items():
        z=paths.get(r["id"],{})
        for name in extra:
            r[name]=z.get(name,-1)
        assert r["deep_receiver"]==int(rows[i][19])
        r["call_distance"]=0 if r["role"] else r["deep_bothcall"]
    for name in ("deep_bothcall","deep_receiver"):
        assert sum(r[name]>0 for r in edits.values())==int(audit[name+"_targets"])
    case=dict(issue=key,repo=audit["repo"],family=mask["family"],scope=audit["scope"])
    for c in ("primary","unique","clean","strict","strict6","frame_gold","outside","gold","retrieved",
              "declared_targets","target_expr","mapped","pool","values_targets","receiver_targets","bothcall_targets"):
        case[c]=int(audit[c])
        if c in mask:
            assert int(mask[c])==case[c]
    for c in (*extra,"call_distance"):
        case[c]=depth(r[c] for r in edits.values())
    case["distance_class"]=("no_declaration" if not actual else "no_root" if not int(g.get("extra_deep_bothcall_roots") or 0)
                              else "unreachable" if case["call_distance"]<0 else "far" if case["call_distance"]>=3 else "near")
    ranks=[]
    order=row_hash(rows)
    with np.load(REPLAY/(key+".npz"),allow_pickle=False) as arrays:
        assert tuple(arrays.files)==MODELS
        for model in MODELS:
            score=arrays[model]
            receipt=pred.pop((key,model))
            check=receipts.pop((key,model))
            assert order==receipt["candidate_order"] and int(receipt["pool"])==len(rows)
            assert score.shape==(len(rows),) and np.isfinite(score).all()
            assert digest(score.astype("<f8").tobytes())==receipt["scores"]
            pos=worst(score)
            assert digest(pos.astype("<i8").tobytes())==check["ranks"]
            assert " ".join(rows[i][1] for i in np.flatnonzero(pos<=10))==check["top10"]
            for i,r in edits.items():
                r[model]=int(np.count_nonzero(score>=score[i]))
                assert r[model]==pos[i]
            p=place(score,y)
            assert p==min((r[model] for r in edits.values()),default=0)
            case[model]=p
            a=b=""
            if p:
                best=score[y].max()
                a=int((score>best).sum())
                b=int((score==best).sum())
                assert a+b==p
            ranks.append(dict(issue=key,model=model,ahead=a,tied=b,rank=p,top10=int(0<p<=10)))
    assert case["initialized"]==int(audit["initialized"])
    return case,ranks,list(edits.values())


def subsets(rows):
    primary=[r for r in rows if r["primary"]]
    return dict(intake=rows,clean=[r for r in rows if r["clean"]],primary=primary,
                stock=[r for r in primary if not r["recovery"]],stock_intake=[r for r in rows if not r["recovery"]],
                outside=[r for r in primary if r["outside"]],unique=[r for r in primary if r["unique"]],
                no_arrow_pair=[r for r in primary if r["issue"] not in ("ARROW-401","ARROW-402")],
                intake_no_arrow_pair=[r for r in rows if r["issue"] not in ("ARROW-401","ARROW-402")],
                secondary=[r for r in rows if not r["primary"] and r["clean"]],
                other=[r for r in rows if not r["primary"]],overlap=[r for r in rows if not r["clean"]],
                strict6=[r for r in rows if r["strict6"]],strict=[r for r in rows if r["strict"]],
                far=[r for r in primary if r["call_distance"]>=3],
                no_path=[r for r in primary if r["call_distance"]<0],
                **{scope:[r for r in rows if r["scope"]==scope] for scope in
                   ("unmapped","unresolved","logger","same_file","adjacent","remote")})


def hit(r,m):
    return int(0<r[m]<=10)


def compare(rows,model):
    n=len(rows)
    blocks=Counter()
    for r in rows:
        blocks[r["repo"]]+=hit(r,model)-hit(r,BASELINE)
    gain=sum(hit(r,model)>hit(r,BASELINE) for r in rows)
    loss=sum(hit(r,model)<hit(r,BASELINE) for r in rows)
    h=sum(hit(r,model) for r in rows)
    b=sum(hit(r,BASELINE) for r in rows)
    need=(4*n+4)//5
    assert gain-loss==sum(blocks.values())==h-b
    return dict(model=model,reports=n,repos=len(blocks),need=need if n else "",hits=h,base_hits=b,
                gains=gain,losses=loss,net=h-b,top1=sum(r[model]==1 for r in rows),
                top3=sum(0<r[model]<=3 for r in rows),fraction=h/n if n else "",
                reaches_threshold=int(h>=need) if n else "",delta_pp=100*(h-b)/n if n else "",
                mrr30=sum(1/r[model] for r in rows if 0<r[model]<=30)/n if n else "",
                p_project=sign(blocks) if len(blocks)>1 else "")


def run():
    assert (dest/"reproduced.sha256").is_file()
    OUT.mkdir(exist_ok=True)
    mask=indexed("masks")
    audit=indexed("all-audit")
    graphs=indexed("graphs","issue","view")
    compiler=indexed("parser")
    predictions=indexed("predictions","issue","model")
    receipts=indexed("ranks","issue","model")
    assert len(predictions)==len(receipts)==980 and len(mask)==len(audit)==70
    labels=defaultdict(set)
    for r in tsv(ROOT/"targets.tsv.gz"):
        k=r["issue"]
        assert k in audit and r["method"] not in labels[k]
        labels[k].add(r["method"])
    cases,ranks,edits=[],[],[]
    with lzma.open(ROOT/"methods.tsv.xz","rt") as f:
        reader=csv.reader(f,delimiter="\t")
        assert next(reader)==HEADER
        for k,it in groupby(reader,lambda r:r[0]):
            c,p,e=grade(k,list(it),labels[k],predictions,receipts,audit.pop(k),mask.pop(k),graphs[k,"all"])
            c["recovery"]=int(compiler[k]["stock_failure"])
            cases.append(c)
            ranks.extend(p)
            edits.extend(e)
    assert not mask and not audit and not predictions and not receipts
    summary=[]
    for family,size in zip(FAMILIES,(45,20,5),strict=True):
        group=[r for r in cases if r["family"]==family]
        assert len(group)==size
        for name,sub in subsets(group).items():
            for model in MODELS:
                summary.append(dict(family=family,group=name,**compare(sub,model)))
    for name,data in (("cases",cases),("ranks",ranks),("edits",edits),("summary",summary)):
        save(OUT/(name+".csv"),data)
    print("verified",len(cases),len(edits),len(ranks))


if __name__=="__main__":
    assert __debug__
    run()
