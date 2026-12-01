"""Build small searchable catalogs from program artifacts without incident data."""
import argparse
from collections import defaultdict
from dataclasses import asdict
from hashlib import sha256
import json
from pathlib import Path

from baseline import build, load_extractor
from eval.rca_flow_projection import FORMAT, PRINTF_LOG, project
from eval.rca_registered_rpc import registrations, resolve
from src.online.trie_matcher import normalize_text


def make(root, extractor_path, legacy):
    registry = registrations(root)
    extractor = load_extractor(extractor_path)
    output = defaultdict(dict)
    counts = defaultdict(int)
    manifest = sha256()
    for path in sorted(root.glob('*/*.json')):
        if path.name.endswith(('.flow.json', '.fsm.json')) or path.name == 'trie.json':
            manifest.update(path.relative_to(root).as_posix().encode() + b'\0' + sha256(path.read_bytes()).digest())
    for trie in sorted(root.glob('*/trie.json')):
        svc = trie.parent.name
        templates = json.loads(trie.read_bytes())['templates']
        prefixes = {str(t['call_node_id']): normalize_text(t['raw_template'].split('<*>')[0]) for t in templates}
        variants = {k: defaultdict(dict) for k in ('saved_direct', 'saved_local', 'rebuilt_direct', 'rebuilt_local')}
        for flow_path in sorted(trie.parent.glob('*.flow.json')):
            counts['flow_files'] += 1
            flow = json.loads(flow_path.read_bytes())
            for graph in flow['methods'].values():
                for node in graph['nodes']:
                    fmt = PRINTF_LOG.search(node['code'].replace(r'\"', '"'))
                    if fmt:
                        for call in node.get('call_node_ids', ()):
                            if str(call) in prefixes:
                                prefixes[str(call)] = normalize_text(FORMAT.split(fmt[1], maxsplit=1)[0])
            by_method = defaultdict(set)
            for call in flow['external_calls']:
                by_method[call['caller_full_name']].add(call['callee_full_name'])
            saved = json.loads(flow_path.with_suffix('').with_suffix('.fsm.json').read_bytes())
            rebuilt = build(extractor, flow, templates)
            for kind, states, transitions in [
                    ('saved', {s['id']: s for s in saved['states']}, saved['transitions']),
                    ('rebuilt', {k: asdict(s) for k, s in rebuilt.states.items()},
                     [asdict(e) for e in rebuilt.transitions])]:
                counts[kind + '_transitions'] += len(transitions)
                for edge in transitions:
                    state = states[edge['source_segment_id']]
                    log_id = str(edge['log_call_node_id'])
                    names = {name: 0 for name in state['external_calls']}
                    for method in state['direct_methods']:
                        for name in by_method[method]:
                            names.setdefault(name, 1)
                    for name, hops in names.items():
                        provider = resolve(name, registry)
                        if not provider or provider[0] == svc:
                            continue
                        for depth in (('local',) if hops else ('direct', 'local')):
                            bucket = variants[kind + '_' + depth][log_id]
                            target = provider[0]
                            bucket[target] = min(bucket.get(target, hops), hops)
        for key, mapping in variants.items():
            anchors = [{'call_id': i, 'prefix': prefixes[i], 'routes': [
                {'target': t, 'method_hops': h} for t, h in sorted(routes.items())]}
                for i, routes in sorted(mapping.items()) if len(prefixes.get(i, '').split()) >= 3]
            output[key][svc] = {'anchors': anchors, 'targets': []}
    catalogs = {'old_flow': legacy, 'registered_flow': project(root, registry=registry)}
    for mode, catalog in catalogs.items():
        output[mode] = {s: {'targets': item['targets'], 'anchors': [
        {'call_id': a['call_id'], 'prefix': a['prefix'], 'routes': [
            {'target': r['target'], 'method_hops': r['method_hops']} for r in a['routes']]}
        for a in item['anchors']]} for s, item in catalog.items()}
    return {'inputs_digest': manifest.hexdigest(), 'counts': dict(counts), 'variants': dict(output)}


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('artifacts', 'extractor', 'old_flow', 'output'):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    result = make(a.artifacts, a.extractor, json.loads(a.old_flow.read_bytes()))
    a.output.write_text(json.dumps(result, sort_keys=True, indent=1) + '\n')
