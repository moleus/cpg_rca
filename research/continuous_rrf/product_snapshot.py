"""Store the information needed to compare the labeled service with every rival."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

CHANNELS = ("error_change", "stack_change", "volume_change")
SOURCES = ("experiments/rca-rank/re3-profiles.jsonl",
           "results/re3-profiles--60.jsonl", "results/re3-profiles-60.jsonl")


def encode(root):
    hashes = {}
    groups = []
    vectors = set()
    for path in SOURCES:
        data = (root / path).read_bytes()
        hashes[path] = sha256(data).hexdigest()
        for line in data.splitlines():
            case = json.loads(line)
            channels = [case["logs"][name] for name in CHANNELS] + [case["scoped_rpc"]]
            services = set().union(*(row.keys() for row in channels)) | {case["label"]}
            rows = {}
            for service in services:
                ranks = []
                for values in channels:
                    score = values.get(service, 0)
                    ranks.append(1 + sum(v > score for v in values.values()) if score > 0 else 0)
                rows[service] = tuple(ranks)
            gold = rows.pop(case["label"])
            vectors.update([gold, *rows.values()])
            groups.append((case["case"], case["dataset"], case["offset_seconds"], gold, [rows[k] for k in sorted(rows)]))
    vocabulary = sorted(vectors)
    ids = {v: i for i,v in enumerate(vocabulary)}
    # Text tables: one small integer per rival; duplicate votes retain separate candidates.
    header = dict(columns=["case","dataset","offset","gold","rivals"], sources_sha256=hashes,
                  channels=[*CHANNELS,"scoped_rpc"], vectors=vocabulary)
    lines = [json.dumps(header, separators=(",",":"))]
    for name,dataset,offset,gold,rivals in groups:
        lines.append(json.dumps([name,dataset,offset,ids[gold],[ids[r] for r in rivals]],
                                separators=(",",":")))
    return "\n".join(lines)+"\n"


def load(path):
    lines = iter(path.read_text().splitlines())
    header = json.loads(next(lines))
    assert header["channels"] == [*CHANNELS, "scoped_rpc"]
    vectors = header["vectors"]
    cases = []
    for line in lines:
        name,dataset,offset,gold,rivals = json.loads(line)
        cases.append((name,dataset,offset,vectors[gold],[vectors[i] for i in rivals]))
    assert len({(i,off) for i,_,off,*_ in cases}) == len(cases) == 270
    return cases


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ranking_dir",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.write_text(encode(args.ranking_dir))
