"""Original artificial regression controls, outside the historical panel."""
import difflib
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import bridge
import labels
from cases import Case, identities
from inputs import check, digest
from reference import compare
import retrieval


def example(old, new):
    path = 'src/main/java/C.java'
    source = lambda body: 'class C {\n' + body + '\n}\n'
    before, after = source(old), source(new)
    diff = ''.join(difflib.unified_diff(after.splitlines(True), before.splitlines(True),
                                        'a/' + path, 'b/' + path))
    buf = BytesIO()
    with ZipFile(buf, 'w') as archive:
        archive.writestr('old/' + path, before)
    ms, _ = retrieval.corpus(buf)
    universe = [m.identity() for m in ms]
    prior, _ = labels.truth(buf, diff, universe)
    direct, detail = labels.truth(buf, diff, universe, mapper=bridge.direct)
    mapping = bridge.verified(detail, {path: before}, {path: after})
    return Case('control', {}, {path: before}, {path: after}, identities(universe, prior), {},
                identities(universe, direct), mapping)


def controls(confusion):
    small = 'int f(){ return 1; }'
    repeat = 'int f(){ return 2; }'
    add = 'int f(){ return 1 + 2; }'
    checks = [
        (small, repeat, 'direct', 1),
        (small, add, 'needs_gap_review', 0),
        (small, 'int f(){ return 1; /* note */ }', 'no_body_change', 0),
        (small, 'int F(){ return 1; }', 'unknown', 0),
        (small, 'int f(int k){ return k; }\nint g(){return 1;}', 'unknown', 0),
        (small+'\nvoid g(){ }', repeat+'\nvoid g(){ f(); }', 'needs_gap_review', 0),
    ]
    for i, (old, new, state, count) in enumerate(checks):
        c = example(old, new)
        check(c.mapping['state'] == state and len(c.direct) == count, 'control failure ' + str(i))
        if i == 2:
            check(confusion(c.prior, compare(c)[0])['fp'] == 1,
                  'trivia FP not detected')
        if i == 5:
            check(len(c.mapping['candidates']['direct']) == 1 and not c.direct
                  and confusion(c.direct, compare(c)[0])['fn'] == 1,
                  'mixed projection or FN tally changed')
    Path('legacy.json').write_text(json.dumps({'demo': dict(prediction=['A'], ground_truth=['a'])}))
    for f, target in [('baseline.py', 'prior.json'), ('eval/metrics.py', 'updated.json')]:
        subprocess.run([sys.executable, '-B', f, '--input', 'legacy.json', '--output', target],
                       check=True, capture_output=True)
    raw = Path('prior.json').read_bytes()
    check(raw == Path('updated.json').read_bytes() and json.loads(raw)['aggregate']['mrr'] == 1,
          'legacy metrics changed')
    return dict(synthetic=len(checks), legacy_equal=True, legacy_sha256=digest(raw))
