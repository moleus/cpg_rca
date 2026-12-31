"""Public inputs only. The prediction program reads buggy/*. No fix fields in that tree."""
import csv, hashlib, io, json, os, re, subprocess, sys, tarfile, time
from pathlib import Path
import datetime as dt

D4J='https://raw.githubusercontent.com/rjust/defects4j/v3.0.1/'
ROOT=D4J+'framework/projects/Gson/'
GSON='https://codeload.github.com/google/gson/tar.gz/'
def sha(b): return hashlib.sha256(b).hexdigest()
def save(p, data):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    if isinstance(data,bytes):p.write_bytes(data)
    else:p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
def get(url,phase,key,seed=None):
    dst=Path('cache')/phase/key
    log=Path('records')/phase/f'{key}.json'
    with open('inputs.csv') as lock:
        expected=next(r for r in csv.DictReader(lock) if r['phase']==phase and r['key']==key)
    assert expected['url']==url
    def validate(data):
        assert sha(data)==expected['sha256'] and len(data)==int(expected['bytes']),key
        return data
    if log.exists() and dst.exists():
        r=json.loads(log.read_text());data=dst.read_bytes()
        assert r['url']==url and r['sha256']==sha(data)
        return validate(data)
    if log.exists() and not json.loads(log.read_text()).get('sha256'):
        raise RuntimeError(f'previous failed download {key}, no retry')
    row={'url':url,'key':key,'phase':phase,'cloud_utc':dt.datetime.now(dt.timezone.utc).isoformat()}
    if seed and Path(seed[0]).exists():
        data=Path(seed[0]).read_bytes()
        row.update({'seed':True,'http':200,'curl_s':seed[1]})
    else:
        dst.parent.mkdir(parents=True,exist_ok=True)
        p=subprocess.run(['curl','-sS','--fail','--max-time','35','--max-filesize','25000000','-w','%{http_code} %{time_total}',url,'-o',str(dst)],capture_output=True,text=True)
        status,secs=p.stdout.split()
        row.update(http=int(status),curl_s=float(secs))
        if p.returncode or status!='200':
            row.update(error=p.stderr); save(log,row);raise RuntimeError(row)
        data=dst.read_bytes()
    validate(data)
    row.update(bytes=len(data),sha256=sha(data));save(dst,data);save(log,row)
    return data
def archive(rev,i,stage):
    assert re.fullmatch('[a-f0-9]{40}',rev)
    d=get(GSON+rev,stage,f'G{i}.tar.gz',('notes/gson-1.tar.gz',.537560) if i==1 and stage=='buggy' else None)
    root=Path(stage)/str(i)
    with tarfile.open(fileobj=io.BytesIO(d),mode='r:gz') as tf:
        names=[m.name for m in tf if m.isfile()]
        matches=[n[:-len('src/main/java/com/google/gson/Gson.java')] for n in names if n.endswith('/src/main/java/com/google/gson/Gson.java')]
        assert len(matches)==1,matches
        base=matches[0]
        if tf.pax_headers.get('comment'):assert tf.pax_headers['comment']==rev
        count=0
        for n in names:
            if '..' in Path(n).parts:raise ValueError(n)
            if n.startswith(base+'src/main/java/') and n.endswith('.java'):
                save(root/'main'/n[len(base+'src/main/java/'):],tf.extractfile(n).read());count+=1
            if stage=='buggy' and n.startswith(base+'src/test/java/') and n.endswith('.java'):
                save(root/'test'/n[len(base+'src/test/java/'):],tf.extractfile(n).read())
            if stage=='buggy' and n in (base+'LICENSE',base+'LICENSE.txt',f'gson-{rev}/LICENSE',f'gson-{rev}/LICENSE.txt',base+'NOTICE',f'gson-{rev}/NOTICE'):
                save(root/Path(n).name,tf.extractfile(n).read())
        save(root/'origin.json',{'url':GSON+rev,'revision':rev,'base':base,'file_count':count})
def cohort():
    csvdata=get(ROOT+'active-bugs.csv','metadata','active-bugs.csv',('notes/gson.csv',None))
    return sorted(csv.DictReader(io.StringIO(csvdata.decode())),key=lambda r:int(r['bug.id']))[:10]
def main():
    save('licences/Defects4J-MIT.txt', get(D4J+'license.txt','metadata','license.txt',('notes/license.txt',None)))
    for row in cohort():
        i=int(row['bug.id'])
        try:
            t=get(ROOT+'trigger_tests/'+str(i),'buggy',f'G{i}.trace',('notes/gson-1.trace',.384241) if i==1 else None)
            save(f'buggy/{i}/trigger_tests.txt',t)
            archive(row['revision.id.buggy'],i,'buggy')
            print(i, t.splitlines()[:2],flush=True)
        except Exception as e: print(i,'ERROR',repr(e),flush=True)
if __name__=='__main__':main()
