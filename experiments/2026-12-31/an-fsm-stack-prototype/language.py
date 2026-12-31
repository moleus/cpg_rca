"""Language checks using only emitted JSON. No CFG or call-stack interpreter here."""
from collections import defaultdict, deque
from hashlib import sha256
import json

H = 10
CYCLIC = {'loop', 'recurse', 'mutual', 'silentPush'}
FINITE = {'adjacent', 'separated', 'join', 'empty', 'twins', 'tail', 'combined', 'tree'}
DEPTHS = [0, 1, 2, 4, 6, 8, 12]


def read(file):
    return json.loads(file.read_text())


def sha(data):
    return sha256(data).hexdigest()


def fingerprint(obj):
    return sha(json.dumps(obj, sort_keys=True, separators=(',', ':')).encode())


def catalog(folder):
    ms = [read(f) for f in sorted(folder.glob('*.fsm.json'))]
    result = {m['entrypoint_full_name'].split(':')[0]: m for m in ms}
    assert ms and len(ms) == len(result)
    return result


class NFA:
    def __init__(self, m, symbol, public=False):
        self.start = frozenset(m['start_states'])
        self.final = (set(m['terminal_states']) if public else
                      {s['id'] for s in m['states'] if s['kind'] == 'RETURN_SEGMENT'})
        self.moves = defaultdict(lambda: defaultdict(set))
        states = {s['id'] for s in m['states']}
        assert self.start <= states and self.final <= states
        for e in m['transitions']:
            u, v = e['source_segment_id'], e['target_segment_id']
            assert u in states and v in states
            self.moves[u][symbol(e)].add(v)

    def advance(self, nodes, label):
        return frozenset(t for n in nodes for t in self.moves[n].get(label, ()))

    def labels(self, nodes):
        return {x for n in nodes for x in self.moves[n]}

    def accepts(self, word):
        s = self.start
        for x in word:
            s = self.advance(s, x)
        return bool(self.final & s)

    def enumerate(self, h):
        # Every reachable word, including those reaching only an incomplete state.
        words, prefixes = set(), set()
        queue = deque([((), self.start)])
        while queue:
            w, states = queue.popleft()
            if states:
                prefixes.add(w)
            if self.final & states:
                words.add(w)
            if len(w) < h:
                queue.extend((w + (x,), self.advance(states, x)) for x in self.labels(states))
            if len(prefixes) > 500000:
                raise OverflowError('prefix budget')
        return words, prefixes

    def exact(self, target):
        # Product of the subset DFA and a trie with an absorbing dead state.
        # Explore every reachable pair even after the first counterexample.
        trie = defaultdict(dict)
        for word in target:
            for i, x in enumerate(word):
                trie[word[:i]][x] = word[:i + 1]
        pairs = {(self.start, ())}
        work = deque([(self.start, (), ())])
        witnesses = {}
        while work:
            s, q, w = work.popleft()
            if bool(s & self.final) != (q in target):
                witnesses.setdefault('extra' if s & self.final else 'miss', w)
            if bool(s) != (q is not None):
                witnesses.setdefault('prefix_extra' if s else 'prefix_miss', w)
            for x in sorted(self.labels(s) | trie[q].keys()):
                pair = self.advance(s, x), trie[q].get(x)
                if pair not in pairs:
                    pairs.add(pair)
                    work.append((*pair, w + (x,)))
                    if len(pairs) > 500000:
                        raise OverflowError('product budget')
        return len(pairs), witnesses


def java_oracle(out):
    data = read(out / 'toys.graph')
    # One print site per source line. A template is a lower-case literal plus a marker.
    lines = {n['id']: int(n['LINE_NUMBER'].strip('"')) for n in data['nodes']
             if n.get('NAME') == '"println"' and n['label'] == '"CALL"'}
    assert len(set(lines.values())) == len(lines) == 54
    templates = read(out / 'built/base/toys/trie.json')['templates']
    sites = {t['call_node_id']: (lines[t['call_node_id']], t['raw_template'], t['method_node_id'])
             for t in templates}
    assert len(sites) == len(lines)
    by_line = {line: (key, text) for key, (line, text, _) in sites.items()}
    observations = defaultdict(list)
    for line in (out / 'toys.txt').read_text().splitlines():
        if line.startswith('@'):
            word = []
            observations[line[1:]].append(word)
        else:
            number, literal = line.split()
            node, text = by_line[int(number)]
            assert text == literal.lower() + ' <*>'
            word.append((node, literal))
    assert set(observations) == CYCLIC | FINITE | {'correlated'}
    assert {node for runs in observations.values() for word in runs for node, _ in word} == set(sites)
    # Independent shape check and proof of horizon saturation for the integer parameters.
    for n in range(17):
        left = ('PR' * 9)[:n]
        for name, expected in {
            'recurse': 'U' * n + 'Z' + 'V' * n + 'D',
            'silentPush': 'W' * n + 'D',
            'mutual': left + left[::-1].translate(str.maketrans('PR', 'QS')) + 'D',
            'loop': 'H' + 'XT' * n + 'XD',
        }.items():
            assert ''.join(x[1] for x in observations[name][n]) == expected
    assert H < 16
    return observations, sites


def compare(m, name, runs, sites, projection, public=False):
    def letter(e):
        node = e['log_call_node_id']
        _, template, owner = sites[node]
        assert template == e['template'] and owner == e['method_node_id']
        return node if projection == 0 else template.removesuffix(' <*>').upper()
    machine = NFA(m, letter, public)
    observed = [tuple(x[projection] for x in w) for w in runs]
    target = set(observed)
    limit = H if name in CYCLIC else max(map(len, target))
    got, prefixes = machine.enumerate(limit)
    words = {w for w in target if len(w) <= limit}
    wanted = {w[:i] for w in target for i in range(min(limit, len(w)) + 1)}
    result = dict(valid=len(words), extra=len(got - words), miss=len(words - got),
                  prefixes=len(wanted), prefix_extra=len(prefixes - wanted),
                  prefix_miss=len(wanted - prefixes), hits=sum(map(machine.accepts, observed)),
                  runs=len(runs), digest=fingerprint([sorted(got), sorted(prefixes)]))
    if name not in CYCLIC:
        pairs, delta = machine.exact(target)
        result.update(pairs=pairs, exact=not delta)
        if projection and delta:
            result['witness'] = {key: ''.join(word) for key, word in delta.items()}
    return result


def compare_toys(out):
    observations, sites = java_oracle(out)
    modes = ['base', 'up', 'public', 'ac', 'semantic8', 'acan8'] + [f'an{k}' for k in DEPTHS]
    detail = {}
    for mode in modes:
        fsms = catalog(out / 'built' / ('up' if mode == 'public' else mode) / 'toys')
        rows = {}
        for name, runs in observations.items():
            f = fsms['toys.Toys.' + name]
            rows[name] = dict(states=len(f['states']), edges=len(f['transitions']),
                              cuts=sum(s['kind'] == 'INCOMPLETE_SEGMENT' for s in f['states']),
                              warned=bool(f['warnings']),
                              **{p: compare(f, name, runs, sites, i, mode == 'public')
                                 for i, p in enumerate(['site', 'text'])})
        detail[mode] = rows
    for p in ['text', 'site']:
        for name in FINITE:
            assert detail['an8'][name][p]['exact'], name
        assert detail['an8']['correlated'][p]['extra'] == 2
        for name in FINITE | CYCLIC:
            for k in DEPTHS:
                r = detail['an' + str(k)][name][p]
                assert r['extra'] == r['prefix_extra'] == 0
                if k >= 12:
                    assert r['miss'] == r['prefix_miss'] == 0
    assert detail['an8'] == detail['acan8']
    return detail


def controls(out, service):
    rows = []
    for line in (out / (service + '.txt')).read_text().splitlines():
        if line.startswith('@@'):
            rows.append((line[2:], []))
        else:
            rows[-1][1].append(line)
    result = {}
    for mode in ['base', 'up', 'ac', 'an8', 'acan8']:
        fsms = catalog(out / 'built' / mode / service)
        statuses = []
        for root, word in rows:
            if root not in fsms:
                statuses.append('no_root')
            else:
                f = NFA(fsms[root], lambda e: e['template'].removesuffix(' <*>'), public=True)
                statuses.append('hit' if f.accepts(word) else 'miss')
        result[mode] = statuses
    if service == 'parcel':
        assert result['acan8'] == ['hit'] * 5 + ['miss']
        assert result['ac'] == ['hit', 'miss'] * 3
    else:
        assert result['acan8'] == ['hit'] * 6 + ['no_root'] * 2
    return result
