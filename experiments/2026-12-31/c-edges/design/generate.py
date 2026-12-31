"""Generate application and opaque queries, keeping all runtime choices separate."""
import csv
import hashlib
import json
import random
import shutil
import sys
from pathlib import Path
import yaml

DESIGN = Path(__file__).parent
rng = random.Random(612)
out = Path(sys.argv[1])
app, hidden = out / 'input', out / 'heldout'
hidden.mkdir(parents=True)
assets = app / 'assets'
assets.mkdir(parents=True)
shutil.copyfile(DESIGN/'Api.java', app/'Api.java')
reports, runs, source = [], [], []


def emit(ref, body, prefix='', annotations='', impl='', static=True):
    cls, method = ref.split('#')
    src = f'{prefix}class {cls}{impl} {{\n'
    mod = 'static ' if static else ''
    src += f'    {annotations}public {mod}String {method}() {{ {body} }}\n}}\n'
    source.append(src)


def asset(name, key, target):
    path = assets/name
    path.parent.mkdir(exist_ok=True, parents=True)
    data = target
    for part in reversed(key.split('.')):
        data = {part: data}
    if name.endswith('.json'):
        text = json.dumps(data, indent=2) + '\n'
    elif name.endswith('.yaml'):
        text = yaml.safe_dump(data)
    else:
        text = f'{key}={target}\n'
    path.write_text(text)


def make(row, i):
    family = row['family']
    key, entry, leaf = (row[k] for k in ('key','entry','leaf'))
    owner, handler = entry.split('#')
    profile = ['north','south','east','west'][i % 4]
    peer = ['south','east','west','north'][i % 4]
    variant = i % 4
    other = owner + 'Archive#' + leaf.split('#')[1]
    diagnostic = f'Ops.log("{row["symptom"]}"); '
    body = f'return Ops.note("{row["detail"]}");'
    alt = f'return Ops.note("alternative {row["detail"].split()[-1]}");'
    selected = '-'
    attr = {}
    if family == 'config':
        selected = ['cart.properties','stations.yaml','pipeline.json','north.properties'][variant]
        asset(selected, key, leaf)
        if variant == 3:
            asset('south.yaml', key, other)
        asset('preview'+str(variant)+'.properties', key+'.backup', other)
        call = f'Ops.read("{key}")'
    elif family == 'resource':
        asset(key, 'renderer', leaf)
        asset('archive/'+key.split('/')[-1], 'renderer', other)
        call = f'Ops.open("{key}")'
        if variant == 3:
            call = 'Ops.open("cards/" + Ops.normalize("PORTRAIT.JSON"))'
    elif family == 'exception':
        source.append(f'class {key} extends RuntimeException {{}}\n')
        exc = key
        if variant in (1,3):
            exc = 'Remote'+key
            source.append(f'class {exc} extends {key} {{}}\n')
        body = body.replace('return ', '') + f' throw new {exc}();'
        attr = dict(annotations=f'@Channel("{key.lower()}") ')
        other_body = alt
        if variant in (1,2):
            other_body = alt.replace('return ', '') + f' throw new {key}();'
        emit(other, other_body, annotations=f'@Channel("test.{key.lower()}") ')
        other = None
        call = f'Ops.send("{key.lower()}")'
    elif family == 'injection':
        interface = owner+'Port'
        source.append(f'interface {interface} {{ String run(); }}\n')
        wire = f'"{key}"' if variant != 2 else ''
        diagnostic = f'@Wire({wire}) {interface} port; public String {handler}() {{ ' + diagnostic
        call = 'port.run()'
        impl = ' implements '+interface
        attr = dict(prefix=f'@Bean("{key}") @Profile("{profile}") ', impl=impl, static=False)
        second = key if variant == 3 else 'alt.'+key
        emit(other, alt, prefix=f'@Bean("{second}") @Profile("{peer}") ', impl=impl, static=False)
        other = None
    elif family == 'name':
        attr = dict(annotations=f'@Action("{key}") @Profile("{profile}") ')
        second = key if variant == 2 else key+'Extra'
        emit(other, alt, annotations=f'@Action("{second}") @Profile("{peer}") ')
        other = None
        call = f'Ops.dispatch("{key}")' if variant != 3 else f'Ops.dispatch(Ops.normalize("{key.upper()}"))'
    else:
        assert family == 'call'
        call = leaf.replace('#','.')+'()'
    if other:
        emit(other, alt)
    emit(leaf, body, **attr)
    emit(row['local'], f'return Ops.note("{row["local_detail"]}");')
    if family == 'injection':
        source.append(f'class {owner} {{\n    {diagnostic}return {call}; }}\n}}\n')
    elif family == 'exception':
        emit(entry, diagnostic+f'try {{ return {call}; }} catch ({key} ex) {{ return "retry"; }}')
    else:
        emit(entry, diagnostic+f'return {call};')

    # Cross-cutting logging, archive and preview methods are textual hard negatives.
    words = row['symptom'].split()
    variants = [words[:-1], words[1:], words[::2], words[1::2], words[:2], words[-2:],
                words[:3], words[-3:], words[:-2], words[2:], words[:1]+words[-1:], words[1:-1]]
    actions = 'summarize restore compare repaint checkpoint archive preview sample retry cancel export replay'.split()
    context = owner+'History'
    src = [f'class {context} {{']
    for action, terms in zip(actions, variants):
        s = ' '.join(terms)
        src.append(f'    public static String {action}() {{ return Ops.note("{s} ({action})"); }}')
    source.append('\n'.join(src+['}\n']))
    mapping = {}
    for kind in ('sparse','rich','control'):
        qid = hashlib.sha256(rng.randbytes(12)).hexdigest()[:12]
        reports.append(dict(qid=qid, text=row[kind]))
        mapping[kind] = qid
    runs.append(dict(scene=i+1, family=family, entry=entry, local=row['local'],
                     profile=profile, config=selected, queries=mapping))


with (DESIGN/'scenes.psv').open() as f:
    for i, row in enumerate(csv.DictReader(f, delimiter='|')):
        make(row, i)
rng.shuffle(reports)
rng.shuffle(source)
(app/'App.java').write_text('\n'.join(source))
(app/'queries.json').write_text(json.dumps(reports, indent=2)+'\n')
(hidden/'cases.json').write_text(json.dumps(runs, indent=2)+'\n')
