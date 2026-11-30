"""Recompute witness outcomes directly from rank vectors, independent of the sweep."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from product_snapshot import CHANNELS, load


def score(vector,k):
    return sum((1/(k+r) for r in vector if r), Fraction(0))


def outcome(rows,width,k):
    hits=[0,0]
    for _,_,_,gold,others in rows:
        rating=score(gold[:width],k)
        if not rating:
            continue
        position=1+sum(score(v[:width],k)>=rating for v in others)
        hits[0]+=position==1
        hits[1]+=position<=3
    return dict(zip(("top1","top3"),hits))


def validate_anchor(rows,path,digest):
    raw=path.read_bytes()
    assert sha256(raw).hexdigest()==digest
    anchor={name:(gold,rivals) for name,_,offset,gold,rivals in rows if offset==0}
    assert len(anchor)==90
    for line in raw.splitlines():
        case=json.loads(line)
        gold,rivals=anchor.pop(case["case"])
        features=[case["logs"][k] for k in CHANNELS]+[case["scoped_rpc"]]
        ranks=[]
        for channel in features:
            ordered=sorted((s for s in channel if channel[s]>0),key=lambda s:-channel[s])
            by_value={}
            for position,service in enumerate(ordered,1):
                by_value.setdefault(channel[service],position)
            ranks.append({s:by_value[channel[s]] for s in ordered})
        def vector(s):
            return [r.get(s,0) for r in ranks]
        names=set().union(*(s.keys() for s in features))
        assert gold==vector(case["label"])
        assert rivals==[vector(s) for s in sorted(names-{case["label"]})]
    assert not anchor


def main():
    directory=Path(__file__).parent
    snapshot=directory/"product-ranks.jsonl"
    rows=load(snapshot)
    checks=0
    for name,result in json.loads((directory/"product-limits.json").read_text()).items():
        mode,offset=name.split("/")
        width=4 if mode.endswith("rpc") else 3
        selected=[r for r in rows if (offset=="pooled" or r[2]==int(offset))
                  and (width==3 or r[1]=="RE3-OB")]
        witnesses={Fraction(60):result["k60"],Fraction(1,4):result["k025"]}
        for metric,maximum in result["maxima"].items():
            for interval in maximum["intervals"]:
                k=Fraction(interval["witness"])
                assert interval["recomputed"][metric]==maximum["maximum"]
                witnesses[k]=interval["recomputed"]
        for k,expected in witnesses.items():
            assert outcome(selected,width,k)==expected,(name,k)
            checks+=1
    print(f"Verified {checks} exact parameter/subset outcomes on 270 rank profiles.")
    if len(sys.argv)>1:
        header=json.loads(snapshot.read_text().splitlines()[0])
        key="experiments/rca-rank/re3-profiles.jsonl"
        validate_anchor(rows,Path(sys.argv[1]),header["sources_sha256"][key])
        print("Verified all 90 zero-offset rank vectors and every rival against the PR #2 source.")


if __name__=="__main__":
    main()
