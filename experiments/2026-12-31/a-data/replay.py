"""Supplemental audit AFTER predictions and labels. No outputs here are inputs to retrieval."""
import os, re, subprocess, tarfile, time
from pathlib import Path
from labels import verify
from acquire import save,sha
from historical import JAR,JHASH,JAVAC

def prepare(i):
    g=Path('gold')/str(i)
    b=Path('buggy')/str(i)
    assert (g/'targets.json').is_file()
    header,error=(b/'trigger_tests.txt').read_text().splitlines()[:2]
    cls,method=header.removeprefix('--- ').split('::')
    assert re.fullmatch(r'[\w.]+',cls) and re.fullmatch(r'\w+',method)
    src=Path('build/later-tests')/str(i)
    with tarfile.open(f'cache/gold/G{i}.tar.gz') as tf:
        for member in tf:
            if not member.isfile():continue
            match=re.fullmatch(r'gson-[a-f0-9]+/gson/src/test/java/([\w/$]+\.java)',member.name)
            if match:save(src/match[1],tf.extractfile(member).read())
    test=src/(cls.replace('.','/')+'.java')
    return b,src,test,cls,method,error

def run(i):
    b,src,test,cls,method,error=prepare(i)
    if not test.is_file():return dict(status='missing_file')
    jar=Path('cache/runtime')/JAR
    assert sha(jar.read_bytes())==JHASH
    out=Path('build/replay')/str(i);out.mkdir(parents=True,exist_ok=True)
    env={'TZ':'America/Los_Angeles','PATH':os.environ['PATH'],'LANG':'C.UTF-8'}
    opts=dict(capture_output=True,env=env,timeout=40)
    c=subprocess.run(JAVAC+['-cp',str(jar),'-d',str(out),'-sourcepath',str(src),*sorted((b/'main').rglob('*.java')),test],**opts)
    save('audit/later-compile-'+str(i)+'.log',c.stdout+c.stderr)
    if c.returncode:return dict(status='compile_error')
    p=subprocess.run(['java','-cp',str(out)+os.pathsep+str(jar),'junit.textui.TestRunner','-m',cls+'.'+method],**opts)
    data=p.stdout+p.stderr
    save('audit/later-run-'+str(i)+'.log',data)
    if p.returncode==0 and b'OK (1 test)' in data: state='passed'
    elif b'Tests run: 1' in data and error.split(':')[0].encode() in data:state='failure_matched'
    else:state='other_failure_or_error'
    return dict(status=state,returncode=p.returncode,message_in_log=error.encode() in data)

if __name__=='__main__':
    verify()
    rows={}
    for i in range(1,11):
        t=time.perf_counter()
        rows[i]=run(i)
        rows[i]['seconds']=time.perf_counter()-t
        print(i,rows[i],flush=True)
    save('audit/later.json',rows)
