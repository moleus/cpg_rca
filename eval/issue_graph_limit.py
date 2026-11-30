"""Can import links rescue issue-to-file search after hiding implementation names?"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import random
import re

import issue_file_retrieval as base

WEIGHTS = (0, .03, .1, .3, 1, 3)


def blind(title, body, sources):
    classes = set()
    for src in sources.values():
        classes.update(re.findall(r"^\s*(?:cdef\s+)?class\s+([A-Za-z_]\w*)", src, re.M))
    q = base.strip_locations(title+"\n"+body)
    q = re.sub(r"```.*?(?:```|$)|~~~.*?(?:~~~|$)", " ", q, flags=re.S)
    q = re.sub(r"`[^`\n]*`|https?://\S+|(?im:^\s*\#.*$)|(?:[\w/.-]+\.)+(?:pyx?|pxd|pxi|h|c|cpp)\b", " ", q)
    q = re.sub(r"\b\w+(?:\.\w+)+\b", " ", q)
    def replace(m):
        token = m.group()
        if token in classes or "_" in token or re.search(r"[a-z][A-Z]",token):
            return " "
        return token
    return re.sub(r"\b[A-Za-z_]\w*\b",replace,q).strip()


def normalize(scores):
    maximum = max(scores.values(),default=0)
    return {p:s/maximum for p,s in scores.items()} if maximum > 0 else scores


def features(scores, edges):
    lexical = normalize(scores)
    positive = sorted((s for s in lexical.values() if s>0), reverse=True)
    threshold = positive[9] if len(positive)>=10 else 0
    seeds = [p for p,s in lexical.items() if s>=threshold and s>0]
    if len(seeds)>10:
        seeds=[p for p in seeds if lexical[p]>threshold]
    support = defaultdict(float)
    for p in seeds:
        for n in edges.get(p, ()):
            support[n] += lexical[p]/len(edges[p])
    return lexical, normalize(support), seeds


def analysis(scores, edges, gold):
    text, support, seeds = features(scores,edges)
    ranks = {}
    for w in WEIGHTS:
        weighted = {p:s+w*support.get(p,0) for p,s in text.items()}
        positions = [sum(t>=weighted[g] for t in weighted.values()) for g in gold if weighted[g]>0]
        ranks[str(w)] = min(positions,default=None)
    # Every file >= g on both inputs has score >= g under EVERY coordinatewise
    # nondecreasing fusion. Count ties against g, just as in the actual ranking.
    bounds={}
    for g in gold:
        bounds[g] = sum(t>=text[g] and support.get(p,0)>=support.get(g,0)
                        for p,t in text.items())
    return {"ranks":ranks,"best_possible_rank_lower_bound":min(bounds.values(),default=None),
            "dominators_including_target":bounds,"seed_count":len(seeds),
            "referred_files":len(support),"gold_referred":len(set(support)&set(gold))}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest",type=Path)
    parser.add_argument("repo",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("shard",type=int)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for case in json.loads(args.manifest.read_text())[args.shard::5]:
        issue=base.api("issues/"+str(case["issue"]))
        fix=base.api("pulls/"+str(case["fix"]))
        merge=fix["merge_commit_sha"]
        base.git(args.repo,"fetch","-q","--depth=2","origin",merge)
        parent=base.git(args.repo,"rev-parse",merge+"^1").strip()
        base.git(args.repo,"checkout","-q","--detach",parent)
        paths=[p for p in base.git(args.repo,"ls-files","pandas").splitlines() if base.public_code(p)]
        sources={p:(args.repo/p).read_text(errors="replace") for p in paths}
        q=blind(issue["title"],(issue["body"] or "").split("### Installed Versions")[0][:4000],sources)
        counter={p:Counter(base.words(p))+Counter(base.words(s)) for p,s in sources.items()}
        lexical=base.bm25(q,counter)
        graph,unparsed=base.imports(sources)
        perm=paths.copy()
        random.Random(261201).shuffle(perm)
        rename=dict(zip(paths,perm))
        placebo={rename[p]:{rename[n] for n in neighbors} for p,neighbors in graph.items()}
        # Labels enter only once features have been produced.
        gold=sorted(set(paths)&set(base.git(args.repo,"diff","--name-only","--diff-filter=M",parent,merge).splitlines()))
        row={**case,"parent":parent,"files":len(paths),"unparsed_python":unparsed,
             "query":q,"query_sha256":hashlib.sha256(q.encode()).hexdigest(),"gold":gold,
             "edited_or_other_activity_after_merge":issue["updated_at"]>fix["merged_at"],
             "real":analysis(lexical,graph,gold),"permuted":analysis(lexical,placebo,gold)}
        (args.output/f"{case['issue']}.json").write_text(json.dumps(row,indent=2))
        print("GRAPH_RESULT",json.dumps({k:v for k,v in row.items() if k!="query"}),flush=True)


if __name__=="__main__":
    main()
