"""One explanatory route in OODT-7. The input line is known after evaluation."""
import sys
import tempfile
from collections import defaultdict, deque
from pathlib import Path
from typing import NamedTuple

from body_signal import observe
from carrier_scan import FAMILIES, EXPR, build, scan_issue, select, worker_for, write


class Step(NamedTuple):
    src: int
    dst: int
    label: str
    site: int


def transitions(g, external):
    # Derived from the AST's first expression, independent of generic operand edges.
    extra = defaultdict(list)
    if external:
        for site,(arity,first,replace) in g.calls.items():
            if replace and first:
                assert arity == 3 and g.nodes[site].value == "replace"
                extra[first].append((site,"commons_replace_first",site))
    return extra


def trace(g, start, sink, families=(), policy="checked", external=True, only_array_call=None):
    """No distance limit. Exclude recursion in the checked diagnostic."""
    assert policy in ("values","receiver","checked","unpaired","bypass")
    raw = policy in ("values","receiver")
    extra = transitions(g,external and not raw)
    state = (start,(),False)
    queue = deque([state])
    prev = {state:None}
    skipped = 0
    while queue:
        current = queue.popleft()
        i, stack, field = current
        if i == sink and not stack:
            path = []
            while prev[current] is not None:
                current, edge = prev[current]
                path.append(edge)
            return list(reversed(path)), len(prev), skipped
        for dst,how,tag in g.edges.get(i,[]) + extra.get(i,[]):
            if how in ("voidReceiver","indexedBuffer"):
                continue
            if how in FAMILIES and how not in families:
                continue
            if how == "array" and only_array_call is not None:
                if not any(b.src==i and b.dst==dst and b.read==only_array_call for b in g.bridges):
                    continue
            new, pending = stack,field
            if raw:
                if policy == "values" and how in ("receiver","unresolvedReceiver"):
                    continue
            elif how == "argument":
                if tag in stack:
                    skipped += 1
                    continue
                new = (*stack,tag)
            elif how == "return":
                assert tag == dst
                if stack:
                    if stack[-1] != tag and policy != "unpaired":
                        continue
                    new = stack[:-1]
                elif not (field and g.calls[tag][0] == 0):
                    continue
                pending = False
            elif how == "store":
                # A field carries the value across separately called accessors.
                # This does not certify receiver aliasing.
                if len(stack)>1 or g.nodes[dst].kind != "instance":
                    continue
                new, pending = (),False
            elif how == "load":
                if g.nodes[i].kind != "instance" or stack:
                    continue
                pending = True
            elif how == "operand":
                if dst == sink:
                    how = "logged_argument"
                elif policy == "bypass" and g.nodes[dst].value == "printCommandLine":
                    how = "formatter_bypass"
                else:
                    continue
            elif how == "receiver":
                if g.nodes[dst].value != "replaceAll":
                    continue
            elif how not in (*FAMILIES,"use","assign","element","transform","yield","commons_replace_first"):
                continue
            after = dst,new,pending
            if after not in prev:
                prev[after] = current, Step(i,dst,how,tag)
                queue.append(after)
    return [], len(prev), skipped


def sample(g, desc, dest):
    logs = observe([desc])[0][0]
    assert len(logs) == 1
    status, literal, hits = select(logs[0], list(g.sites.values()))
    assert status == "unique" and len(hits) == 1
    sink, = hits
    info, = [s.id for s in g.sites.values() if s.line==100 and s.level=="INFO"]
    assert g.sites[sink].line == 106 and g.sites[sink].level == "WARNING" and info not in literal
    assert g.nodes[sink].path.endswith("/ExternMetExtractor.java")
    source = [(i,n) for i,n in enumerate(g.nodes) if n and n.line==79
              and n.path.endswith("/ExternConfigReader.java") and n.kind in EXPR]
    read, = [i for i,n in source if n.kind=="read" and n.value=="binPath"]
    stored, = [i for i,n in source if n.kind=="write" and n.value=="binPath"]
    assert g.nodes[read].decl == g.nodes[stored].decl > 0
    info_call, = [i for i in g.calls if g.nodes[i].path==g.nodes[sink].path and
                  g.nodes[i].line==101 and g.nodes[i].value=="printCommandLine"]
    warn_call, = [i for i in g.calls if g.nodes[i].path==g.nodes[sink].path and
                  g.nodes[i].line==108 and g.nodes[i].value=="printCommandLine"]
    rows, proofs = [], []
    def test(name,start,mask,policy="checked",external=True,only=None,goal=sink,save=False):
        enabled = [f for j,f in enumerate(FAMILIES) if mask & (1<<j)]
        path,states,loops = trace(g,start,goal,enabled,policy,external,only)
        assert not loops, "a repeated active call requires a separate recursion analysis"
        pairs = [(edge.label,edge.site) for edge in path if edge.label in ("argument","return")
                 and edge.site in (info_call,warn_call)]
        rows.append(dict(experiment=name,start=start,sink=goal,policy=policy,mask=mask,
                         families=" ".join(enabled),external=int(external and policy not in ("values","receiver")),
                         only_array_call=only or 0,states=states,repeated_calls=loops,
                         steps=len(path) if path else -1,formatter=" ".join(f"{a}@{b}" for a,b in pairs),
                         bypass=int(any(e.dst in (info_call,warn_call) and
                                        e.label in ("operand","formatter_bypass") for e in path))))
        if save and path:
            certificate(g,name,mask,path,proofs)
        return path

    for policy in ("values","receiver"):
        for i,n in source:
            assert not test("original_"+n.kind,i,0,policy)
    for mask in range(8):
        test("plain",read,mask,"receiver",save=mask in (3,7))
        path = test("carriers",read,mask,save=mask==7)
        assert bool(path) == (mask == 7)
        if path:
            assert [e.label for e in path if e.label in FAMILIES] == list(FAMILIES)
            assert all(e.label != "operand" for e in path)
            assert [e.label for e in path].count("commons_replace_first") == 2
            assert [(e.label,e.site) for e in path if e.site in (warn_call,info_call)] == [
                ("argument",warn_call),("return",warn_call)]
            assert stored in {e.dst for e in path}
            assert path[-1].dst == sink
    assert test("from_write",stored,7,save=True)
    assert not test("no_library_summary",read,7,external=False)
    assert test("allow_formatter_bypass",read,3,"bypass",save=True)
    assert not test("only_info_input",read,7,only=info_call)
    assert test("allow_wrong_return",read,7,"unpaired",only=info_call,save=True)
    assert test("info_counterfactual",read,7,only=info_call,goal=info,save=True)
    print("verified",sink,g.stats["digest"],len(rows),flush=True)
    write(dest/"ablations.csv", rows)
    write(dest/"witness.csv", proofs)


def certificate(g,name,mask,path,out):
    for j,e in enumerate(path,1):
        a,b = g.nodes[e.src],g.nodes[e.dst]
        assert j==1 or path[j-2].dst==e.src
        def describe(i):
            if not i:
                return ""
            p = g.nodes[i]
            return f"{i}@{p.path}:{p.line}/{p.kind}/{p.value}"
        bridge = None
        if e.label in FAMILIES:
            bridge, = [x for x in g.bridges if (x.src,x.dst,x.write)==(e.src,e.dst,e.site)]
        out.append(dict(experiment=name,mask=mask,step=j,src=e.src,dst=e.dst,edge=e.label,
                        source=describe(e.src),target=describe(e.dst),site=describe(e.site),
                        variable=describe(bridge.decl) if bridge else "",
                        consumer=describe(bridge.read) if bridge else "",
                        write_end=bridge.end if bridge else "",read_start=bridge.start if bridge else "",
                        source_declaration=a.decl,target_declaration=b.decl))


def run(dest):
    from atlas.ninth import descriptions
    desc = descriptions()["OODT-7"]
    with tempfile.TemporaryDirectory() as scratch:
        worker = worker_for(build(Path(scratch)))
        try:
            g,_ = scan_issue(worker,"OODT-7",dump=True)
        finally:
            worker.close()
    sample(g,desc,dest)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    run(Path(sys.argv[2]))
