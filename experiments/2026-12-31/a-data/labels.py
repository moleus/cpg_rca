"""Evaluation data only. Requires a sealed prediction set before any label fetch."""
from pathlib import Path
import json
from acquire import ROOT, cohort, archive, get, save, sha

def verify():
    hashes=json.loads(Path('SEAL.json').read_text())
    for name,digest in hashes.items():
        assert sha(Path(name).read_bytes())==digest, name
    assert all(f'predictions/{i}.json' in hashes for i in range(1,11))

def collect():
    verify()
    for row in cohort():
        i=int(row['bug.id'])
        try:
            patch=get(ROOT+f'patches/{i}.src.patch','gold',f'G{i}.src.patch')
            save(f'gold/{i}/isolated.patch',patch)
            archive(row['revision.id.fixed'],i,'gold')
            print(i,len(patch),flush=True)
        except Exception as e: print(i,'ERROR',repr(e),flush=True)

import re, subprocess, hashlib, time

def blob(data):
    return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()

def active(s):
    return s.strip() and not s.lstrip().startswith(('//','/*','*','*/'))

def validate(parts, fixed):
    """D4J source patches run fixed -> benchmark-buggy. Check both Git blob prefixes."""
    a,b=re.search(r'^index (\w+)\.\.(\w+)',parts,re.M).groups()
    assert blob(fixed).startswith(a)
    src=fixed.decode().splitlines(keepends=True)
    dst=[]; cursor=0
    for chunk in re.split(r'^@@ ',parts,flags=re.M)[1:]:
        desc,*body=chunk.splitlines(keepends=True)
        left=int(re.match(r'-(\d+)',desc)[1])-1
        assert left>=cursor
        dst.extend(src[cursor:left]);cursor=left
        for line in body:
            if line[0] in ' -':
                assert src[cursor]==line[1:]
                cursor+=1
            if line[0] in ' +':dst.append(line[1:])
    dst.extend(src[cursor:])
    data=''.join(dst).encode()
    return data,blob(data).startswith(b),b,blob(data)

def hunks(old,fixed):
    """Return one-based old/new intervals. For zero-length intervals the index is the preceding line."""
    p=subprocess.run(['git','diff','--no-index','--no-color','--no-ext-diff','-U0','--ignore-space-at-eol',
                      '--',str(old),str(fixed)],capture_output=True,text=True)
    assert p.returncode in (0,1),p.stderr
    oldlines=old.read_text().splitlines();newlines=fixed.read_text().splitlines()
    for a,n,b,m in re.findall(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@',p.stdout,re.M):
        a,n,b,m=int(a),int(n or 1),int(b),int(m or 1)
        removed=[i for i in range(a,a+n) if active(oldlines[i-1])]
        added=[i for i in range(b,b+m) if active(newlines[i-1])]
        if removed or added:yield dict(old=a,n=n,new=b,m=m,removed=removed,added=added)

def overlap(x,y,fixed):
    # Both diffs point to the identical fixed tree. Deletions agree at the same fixed gap.
    if set(x['added'])&set(y['added']): return True
    l,r=sorted((x['new'],y['new']))
    return x['m']==y['m']==0 and not any(active(s) for s in fixed[l:r])

def containing(methods,line):
    matches=[m for m in methods if m['lo']<=line<=m['hi']]
    return min(matches,key=lambda m:m['hi']-m['lo'])['symbol'] if matches else None

def assign(methods,h):
    if h['removed']:
        return {containing(methods,ln) for ln in h['removed']}-{None}
    a=h['old']
    if not h['n']:left,right=a,a+1
    else:left,right=a-1,a+h['n']
    lm=containing(methods,left)
    return {lm} if lm and lm==containing(methods,right) else set()

def label(i):
    g=Path('gold')/str(i); b=Path('buggy')/str(i)
    prediction=json.loads(Path(f'predictions/{i}.json').read_text())
    paths={str(p.relative_to(r/'main')) for r in (b,g) for p in (r/'main').rglob('*.java')}
    def read(path):return path.read_bytes() if path.exists() else None
    changed=sorted(p for p in paths if read(g/'main'/p)!=read(b/'main'/p))
    aligned=[];labels=set()
    for block in (g/'isolated.patch').read_text().split('diff --git ')[1:]:
        p=re.search(r'^--- a/gson/src/main/java/(.+)$',block,re.M)[1]
        assert p in changed and '..' not in p
        old=b/'main'/p; fx=g/'main'/p; iso=g/'isolated'/p
        data,ok,expected,actual=validate(block,fx.read_bytes())
        save(iso,data)
        if not ok:
            # One stale patch header in the frozen set. Accept only if the
            # reconstructed old lines agree with upstream modulo comments and blank lines.
            def normalized(path):
                return [s.partition(' //')[0].strip() for s in path.read_text().splitlines() if active(s)]
            assert normalized(old)==normalized(iso),p
        methods=[m for m in prediction['methods'] if m['path']==p]
        upstream=list(hunks(old,fx)); isolated=list(hunks(iso,fx))
        pairs=[]; skipped=[]
        for j,h in enumerate(isolated):
            match=[u for u in upstream if overlap(u,h,fx.read_text().splitlines())]
            if not match:skipped.append(j)
            for u in match:
                syms=assign(methods,u);labels.update(syms)
                pairs.append(dict(isolated_hunk=j,upstream_hunk=u,symbols=sorted(syms)))
        aligned.append(dict(path=p,blob_verified=ok,expected=expected,actual=actual,isolated=isolated,matched=pairs,unmatched=skipped,
                            identical_old=old.read_bytes()==iso.read_bytes(),upstream_hunks=len(upstream)))
    return dict(id=i,upstream_changed=changed,files=aligned,symbols=sorted(labels))

if __name__=='__main__':
    collect()
    ts={}
    for i in range(1,11):
        t=time.perf_counter()
        x=label(i)
        ts[i]=time.perf_counter()-t
        save(f'gold/{i}/targets.json',x)
        print(i,[(f['path'].split('/')[-1],len(f['isolated']),f['unmatched']) for f in x['files']],x['symbols'])
    save('build/labels-time.json',ts)
