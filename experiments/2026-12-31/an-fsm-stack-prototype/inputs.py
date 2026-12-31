"""One real builder DOT parse per input, followed by a lossless node-link interchange."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0, str(Path.cwd()))
import builder


def read_graph(out, service):
    return nx.node_link_graph(json.loads((out / (service + '.graph')).read_text()), edges='edges')


def digest(data):
    return sha256(data).hexdigest()


def parse(out, service):
    source = out / 'services' / service
    g = builder.load_cpg(source / 'export.dot')
    native = source / 'native.tsv'
    with native.open() as f:
        truth = Counter((r['call'], r['method']) for r in csv.DictReader(f, delimiter='\t'))
    calls = Counter((a, b) for a, b, d in g.edges(data=True) if d['label'] == '"CALL"')
    assert truth == calls and calls
    data = nx.node_link_data(g, edges='edges')
    (out / (service + '.graph')).write_text(json.dumps(data))
    assert nx.node_link_data(read_graph(out, service), edges='edges') == data
    result = dict(nodes=len(g), edges=g.number_of_edges(), call_edges=calls.total(),
                  dot_multiset=digest('\n'.join(sorted((source / 'export.dot').read_text().splitlines())).encode()),
                  native=digest(native.read_bytes()), traces=digest((out / (service + '.txt')).read_bytes()))
    (out / (service + '.input')).write_text(json.dumps(result, indent=2))
    print(service, result)


if __name__ == '__main__':
    parse(Path.cwd().parent, sys.argv[1])
