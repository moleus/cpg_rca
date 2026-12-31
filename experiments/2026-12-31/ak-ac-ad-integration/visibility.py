"""Read-only observation of base semantic construction, outside all timed CLI paths."""
import json
import os
from pathlib import Path
import sys
import networkx as nx

work = Path(sys.argv[1]).resolve()
os.chdir(work)
sys.path.insert(0, str(work / "base"))
from src.offline.flow import EntrypointFlow


def call_ids(semantic):
    return {c for u in semantic.nodes.values() for c in u.call_node_ids}


class Visibility(EntrypointFlow):
    def _merge_returns(self, graph):
        self.before = call_ids(graph)
        super()._merge_returns(graph)
        self.merged = call_ids(graph)

    def _prune_unreachable(self, graph):
        assert self.merged == call_ids(graph)
        super()._prune_unreachable(graph)


g = nx.node_link_graph(json.loads(Path("graph.json").read_text()), edges="edges")
a = json.loads(Path("base.audit.json").read_text())
records = a["records"]
tpl, = json.loads(Path("base-1/cli/trie.json").read_text())["templates"]
log = tpl["call_node_id"]
assert records[log]["caller"].endswith(".getOptionObject:java.lang.Object(java.lang.String)")
flow = Visibility(g, max_depth=5)
groups = dict(lost_before_merge=set(), lost_in_merge=set(), lost_in_prune=set(), retained=set())
for owner, mid in flow._fn_index.items():
    method = flow._mc.build(mid)
    semantic = flow._build_semantic_graph(method)
    expected = {c for u in a["units"][owner].values() for c in u["call_node_ids"]}
    assert expected == call_ids(semantic)
    raw = {s.node_id for s in method.call_sites} & records.keys()
    after, merged, before = (cs & raw for cs in (expected, flow.merged, flow.before))
    assert after <= merged <= before
    for group, ids in zip(groups.values(), (raw-before, before-merged, merged-after, after)):
        group.update(ids)
assert sum(map(len, groups.values())) == len(records) == len(set.union(*groups.values()))
summary = {name: dict(sites=len(ids), internal=sum(bool(records[c]["truth"]) for c in ids),
                      contains_log_site=log in ids) for name, ids in groups.items()}
Path("visibility.json").write_text(json.dumps(summary, indent=2)+"\n")
print(summary)
