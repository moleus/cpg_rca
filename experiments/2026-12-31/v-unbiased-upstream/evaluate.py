"""Align by fixture, relative file, start line and method name, then micro-score sets."""
from collections import defaultdict
import hashlib
import itertools
import json
from pathlib import Path
import sys
from score import audit, counts
from legacy import replay


def oracle(file):
    decl, body, calls = set(), set(), []
    for line in file.read_text().splitlines():
        case, tag, method, kind, *tail = line.split('\t')
        caller = (case, method)
        if tag == 'M':
            if caller in decl:
                raise ValueError('duplicate method')
            decl.add(caller)
            if kind == 'body':
                body.add(caller)
        elif tag == 'C':
            target, possible = tail
            calls.append((caller, kind, target, possible.split(',') if possible else []))
        else:
            raise ValueError('bad oracle record')
    return decl, body, calls


def joern(file):
    graph = defaultdict(lambda: dict(methods=[], edges=[], external=0, external_edges=0))
    ids = {}
    for line in file.read_text().splitlines():
        tag, case, a, b, *tail = line.split('\t')
        row = graph[case]
        if tag == 'M':
            path, start, end, external, signature = tail
            ident = f'{path}#{start}#{b}'
            if external == 'true':
                row['external'] += 1
                ids[case, a] = None
            else:
                if ident in row['methods']:
                    raise ValueError('ambiguous Joern method')
                row['methods'].append(ident)
                ids[case, a] = ident
        elif tag == 'C':
            edge = [ids[case, a], ids[case, b]]
            if None in edge:
                row['external_edges'] += 1
            else:
                row['edges'].append(edge)
        else:
            raise ValueError('unexpected reference or record')
    return graph


def pair_set(records, field):
    return {((case, a), (case, b)) for case, r in records.items() for a, b in r[field]}


def summarize(data, legacy, upstream, later=None):
    decl, body, calls = data
    cases = {case for case, _ in decl}
    # Freeze all within-program pairs before matching any prediction.
    scope = {(u, v) for u, v in itertools.product(body, body) if u[0] == v[0]}
    expected = {(u, (u[0], t)) for u, _, _, targets in calls for t in targets}
    fixed = {(u, (u[0], t)) for u, kind, _, targets in calls if kind == 'fixed' for t in targets}
    virtual = {u for u, kind, _, _ in calls if kind == 'virtual'}
    stable_scope = {(u, v) for u, v in scope if u not in virtual}
    if not expected <= scope:
        raise ValueError('unmapped oracle endpoint')
    graphs = {'old': legacy, 'joern': upstream}
    if later is not None:
        graphs['later'] = later
    coverage, predictions = {}, {}
    for name, records in graphs.items():
        if cases != set(records):
            raise ValueError('incomplete fixture set')
        methods = {(c, m) for c, r in records.items() for m in r['methods']}
        coverage[name] = dict(mapped_declarations=len(decl & methods),
                              missing_declarations=len(decl - methods),
                              other_internal_nodes=len(methods - decl))
        if name == 'old' and not body <= methods:
            raise ValueError('cannot replay through_test with missing source bodies')
        predictions[name] = pair_set(records, 'edges')
        if name != 'joern':
            predictions[name + '_direct'] = pair_set(records, 'direct')
    # through_test never participates in building the independent expected set.
    flagged = expected & pair_set(legacy, 'flagged')
    comparison = audit(expected, predictions['old'] & scope, predictions['joern'] & scope, flagged)
    own_hits, joern_hits = (predictions[name] & expected for name in ('old', 'joern'))
    joint = dict(both=len(own_hits & joern_hits), old_only=len(own_hits - joern_hits),
                 joern_only=len(joern_hits - own_hits), neither=len(expected - own_hits - joern_hits))
    covered = {k: counts(expected, v & scope) for k, v in predictions.items()}
    stable = {k: counts(expected & stable_scope, v & stable_scope) for k, v in predictions.items()}
    return dict(programs=len(cases), declarations=len(decl), bodies=len(body), pairs=len(scope),
                sites=len(calls), virtual_sites=sum(k == 'virtual' for _, k, _, _ in calls),
                external_declarations_at_sites=sum(t == '-' for _, _, t, _ in calls),
                virtual_without_local_body=sum(k == 'virtual' and not ts for _, k, _, ts in calls),
                virtual_multiple_bodies=sum(k == 'virtual' and len(ts) > 1 for _, k, _, ts in calls),
                fixed_positive_edges=len(fixed), virtual_positive_edges=len(expected - fixed),
                programs_with_positive_edges=len({u[0] for u, _ in expected}),
                mapping=coverage, excluded_internal_edges={k: len(v - scope) for k, v in predictions.items()},
                joern_external_or_operator_rows=sum(r['external_edges'] for r in upstream.values()),
                filter=comparison, joint=joint, fixed_universe=covered,
                no_virtual_callers=dict(pairs=len(stable_scope), expected=len(expected & stable_scope),
                                        scores=stable))


def measure(folder):
    def load(name):
        return json.loads((folder / (name + '.json')).read_text())

    control = oracle(folder/'control.tsv')
    fixtures = oracle(folder/'truth.tsv')
    upstream = joern(folder/'edges.tsv')
    own = load('control')
    if set(own) != {'plain', 'with_abstract'} or len(load('a420a29')) != 16:
        raise ValueError('unexpected corpus')
    result = dict(synthetic=load('synthetic'),
                  javac_sha256={f: hashlib.sha256((folder/f).read_bytes()).hexdigest()
                                for f in ('control.tsv', 'truth.tsv')},
                  controls={})
    for case in sorted(own):
        subset = ({m for m in control[0] if m[0] == case}, {m for m in control[1] if m[0] == case},
                  [r for r in control[2] if r[0][0] == case])
        r = summarize(subset, {case: own[case]}, {case: upstream.pop(case)})
        result['controls'][case] = {k: r[k] for k in ('sites', 'virtual_without_local_body', 'mapping', 'filter')}
    result['mre'] = summarize(fixtures, load('a420a29'), upstream, load('33d7729'))
    positives = {(u, (u[0], t)) for u, _, _, targets in control[2] + fixtures[2] for t in targets}
    result['historical_comparator'] = replay(folder, positives)
    for section, metrics in dict(mre=result['mre'], **result['controls']).items():
        filt = metrics['filter']
        for mode, prefix in [('conditional', 'conditional_'), ('unfiltered', '')]:
            legacy = result['historical_comparator'][mode][section]
            if legacy['expected'] != filt[prefix + 'expected']:
                raise ValueError('denominator replay mismatch')
            for graph, name in [('own', 'own'), ('upstream', 'joern')]:
                hits = filt[graph]['conditional_hits'] if prefix else filt[graph]['fixed']['hits']
                if legacy[name + '_hits'] != hits:
                    raise ValueError('historical projection changed hit counts')
    return result


if __name__ == '__main__':
    print(json.dumps(measure(Path(sys.argv[1])), indent=2, sort_keys=True))
