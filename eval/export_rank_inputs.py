"""Export public, sufficient candidate features for offline fusion comparisons."""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path

from .runtime_fusion import load_data


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs",type=Path)
    parser.add_argument("dataset")
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    cases=[]
    for offset in (0,60):
        for r in load_data(args.inputs,offset):
            if r["dataset"]!=args.dataset:
                continue
            channels={}
            for service,vector in zip(r["services"],r["x"]):
                channels[service]=[[float(vector[i]),round(1/vector[i+1]) if vector[i+1] else 0]
                                   for i in (0,2,4)]
            cases.append(dict(case=r["case"],dataset=r["dataset"],label=r["label"],fault=r["fault"],
                              offset=offset,services=channels))
    expected=180 if args.dataset.startswith("RE2-") else 60
    assert len(cases)==expected
    packed=gzip.compress(json.dumps(cases,separators=(",",":"),sort_keys=True).encode(),mtime=0)
    args.out.write_bytes(packed)
    print("RCA_FEATURE_DIGEST",hashlib.sha256(packed).hexdigest())
    # Small numbered lines support independent recovery if the artifact URL expires.
    encoded=base64.b64encode(packed).decode()
    for i in range(0,len(encoded),3000):
        print("RCA_FEATURE_CHUNK",i//3000,encoded[i:i+3000])


if __name__=="__main__":
    main()
