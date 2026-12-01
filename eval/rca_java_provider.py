"""Resolve a Java gRPC addService call through actual CPG receiver and argument edges."""
from collections import defaultdict
import re
import subprocess

BASE = re.compile(r"(?:L)?(?:[\w$]+[./])*([A-Za-z_]\w*)Grpc[.$/]\1ImplBase;?")
BUILDER = re.compile(r"^io\.grpc\.(?:[\w$]+\.)*[\w$]*ServerBuilder(?:[.$:]|$)")
# Ask Graphviz to parse the DOT syntax. Only scalar identity/type fields cross this interface.
PROJECTION = r'''
N {
  printf("N\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\t%s\n",$.name,$.label,
    aget($,"NAME"),aget($,"METHOD_FULL_NAME"),aget($,"TYPE_FULL_NAME"),aget($,"ARGUMENT_INDEX"),
    aget($,"FULL_NAME"),aget($,"GENERIC_SIGNATURE"),aget($,"INHERITS_FROM_TYPE_FULL_NAME"),
    aget($,"IS_EXTERNAL"),aget($,"FILENAME"),aget($,"LINE_NUMBER"));
}
E[$.label=="ARGUMENT" || $.label=="RECEIVER" || $.label=="AST"] {
  printf("E\t%s\t%s\t%s\n",$.tail.name,$.head.name,$.label);
}
'''


def registry_calls(dot_path, anchors):
    out=subprocess.run(["gvpr",PROJECTION,str(dot_path)],check=True,capture_output=True,text=True)
    nodes={}
    links=defaultdict(list)
    declared=defaultdict(list)
    parents=defaultdict(list)
    for line in out.stdout.splitlines():
        fields=line.split("\t")
        if len(fields)==4 and fields[0]=="E":
            _,src,dst,kind=fields
            if kind=="AST":
                parents[dst].append(src)
            else:
                links[src,kind].append(dst)
        elif len(fields)==13 and fields[0]=="N":
            _,key,label,name,method,typ,index,full,sig,base,external,filename,lineno=fields
            nodes[key]=(name,method,typ,index,lineno,label,full)
            if label=="TYPE_DECL" and external=="false" and full:
                signatures={m[1] for v in (sig,base) for m in [BASE.fullmatch(v)] if m}
                if len(signatures)==1:
                    declared[full].append((next(iter(signatures)),key,filename,lineno))
    for method,anchor,flow in anchors:
        raw=nodes.get(str(anchor["node_id"]))
        if raw is None or raw[4]!=str(anchor.get("line","")):
            continue
        for key in anchor["call_node_ids"]:
            key=str(key)
            call=nodes.get(key)
            if not call or call[5]!="CALL" or call[0]!="addService":
                continue
            # A different build may reuse the same numeric CPG ids. Require the physical
            # call, FLOW anchor, and named owning method on one unambiguous AST chain.
            current=key
            path=set()
            while current in nodes and current not in path:
                path.add(current)
                if nodes[current][5]=="METHOD" or len(parents[current])!=1:
                    break
                current=parents[current][0]
            if str(anchor["node_id"]) not in path or current not in nodes or nodes[current][5:]!=("METHOD",method):
                continue
            receiver=[nodes[k] for k in links[key,"RECEIVER"] if k in nodes]
            if len(receiver)!=1 or not (BUILDER.match(receiver[0][1]) or BUILDER.match(receiver[0][2])):
                continue
            args=[nodes[k] for k in links[key,"ARGUMENT"] if k in nodes and nodes[k][3]=="1"]
            if len(args)!=1 or len(declared[args[0][2]])!=1:
                continue
            contract,type_id,filename,type_line=declared[args[0][2]][0]
            yield contract,{"method":method,"node_id":key,"line":call[4],"flow":flow,
                            "contract":contract,"language":"java","implementation":args[0][2],
                            "type_node_id":type_id,"type_file":filename,"type_line":type_line}
