"""Cross-check lexical owners with an independent parser. Does not resolve target names."""
import csv
import gzip
import hashlib
import os
import subprocess
import sys
from pathlib import Path
from collections import Counter, defaultdict
from tree_sitter import Language, Parser
import tree_sitter_java


def scope(node):
    # An enum member is itself a constructor site in javac.
    if node.type=="enum_constant":
        return "static_field"
    parent=node.parent
    while parent is not None:
        kind=parent.type
        if kind in ("method_declaration","constructor_declaration","class_body"):
            return "other"
        if kind in ("constant_declaration","enum_constant"):
            return "static_field"
        if kind=="field_declaration":
            static=any(t.type=="static" for m in parent.children if m.type=="modifiers" for t in m.children)
            return "static_field" if static else "instance_field"
        if kind=="static_initializer":
            return "static_block"
        if kind=="block" and parent.parent.type in ("class_body","enum_body_declarations"):
            return "instance_block"
        parent=parent.parent
    return "other"


def csv_summary(folder):
    with (folder/"contexts.csv").open() as f:
        return list(csv.DictReader(f))


def check(mirrors,folder):
    sources=defaultdict(lambda:defaultdict(Counter))
    with gzip.open(folder/"sites.tsv.gz","rt") as f:
        for r in csv.DictReader(f,delimiter="\t"):
            if r["group"]=="explicit":
                sources[r["issue"]][r["file"]][int(r["line"]),r["context"]]+=1
    parser=Parser(Language(tree_sitter_java.language()))
    with (folder/"graphs.csv").open() as f:
        records=list(csv.DictReader(f))
    out=csv.DictWriter(sys.stdout,fieldnames=("issue","files","sites","agreed","unparsed",
                       "missing","min_enum","max_enum","same_line_excess"),lineterminator="\n")
    out.writeheader()
    totals=Counter()
    for r in records:
        issue=r["issue"]
        with (Path('results/fifteenth-census.csv')).open() as f:
            c,=[a for a in csv.DictReader(f) if a["issue"]==issue]
        env=dict(os.environ,GIT_NO_REPLACE_OBJECTS="1",GIT_NO_LAZY_FETCH="1")
        cmd=["git","-C",str(mirrors/(c["repo"]+".git"))]
        tree=subprocess.check_output(cmd+["rev-parse",r["parent"]+"^{tree}"],env=env).decode().strip()
        assert tree==c["tree"]
        raw=subprocess.check_output(cmd+["ls-tree","-rz",tree],env=env)
        blobs={name.decode():hdr.split()[2] for hdr,name in
               (line.split(b"\t",1) for line in raw.split(b"\0") if line)}
        counts=Counter()
        with subprocess.Popen(cmd+["cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=env) as git:
            for path,requests in sorted(sources[issue].items()):
                oid=blobs[path]
                git.stdin.write(oid+b"\n")
                git.stdin.flush()
                h,kind,n=git.stdout.readline().split()
                data=git.stdout.read(int(n))
                assert h==oid and kind==b"blob" and git.stdout.read(1)==b"\n"
                assert hashlib.sha1(b"blob "+n+b"\0"+data).hexdigest()==oid.decode()
                root=parser.parse(data).root_node
                counts["files"]+=1
                counts["sites"]+=sum(requests.values())
                if root.has_error:
                    counts["unparsed"]+=sum(requests.values())
                    continue
                pending=[root]
                observed=Counter()
                enums=Counter()
                while pending:
                    t=pending.pop()
                    if t.type in ("method_invocation","object_creation_expression","enum_constant"):
                        key=t.start_point.row+1,scope(t)
                        observed[key]+=1
                        if t.type=="enum_constant":
                            enums[key]+=1
                    pending.extend(t.named_children)
                counts["agreed"]+=sum((requests & observed).values())
                counts["missing"]+=sum((requests-observed).values())
                # There may be other candidates on the same line. No one-to-one
                # parser ID is assumed. Bound the direct enum constant contribution.
                for k,required in requests.items():
                    counts["min_enum"]+=max(0, required-(observed[k]-enums[k]))
                    counts["max_enum"]+=min(required,enums[k])
                    counts["same_line_excess"]+=max(0,required-1)
        totals.update(counts)
        out.writerow({k:issue if k=="issue" else counts[k] for k in out.fieldnames})
    assert totals["sites"]==totals["agreed"]+totals["missing"]+totals["unparsed"]
    assert totals["agreed"] == sum(int(r["sites"]) for r in csv_summary(folder))


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Enable assertions")
    check(Path(sys.argv[1]),Path(sys.argv[2]))
