"""Look up only the first trigger on unaltered upstream tests and execute if present."""
from pathlib import Path
import os, re, subprocess, time
from acquire import get,save,sha

JAR='junit-4.13.2.jar'
JURL='https://repo.maven.apache.org/maven2/junit/junit/4.13.2/'+JAR
JHASH='8e495b634469d64fb8acfa3495a065cbacc8a0fff55ce1e31007be4c16dc57d3'
JAVAC=['java','-m','jdk.compiler/com.sun.tools.javac.Main','-proc:none','-source','8','-target','8','-encoding','UTF-8']

def check(i):
    d=Path('buggy')/str(i)
    header,error=(d/'trigger_tests.txt').read_text().splitlines()[:2]
    cls,method=header.removeprefix('--- ').split('::')
    assert re.fullmatch(r'[\w.]+',cls) and re.fullmatch(r'\w+',method)
    test=d/'test'/(cls.replace('.','/')+'.java')
    if not test.exists():return {'status':'class_missing'}
    if not re.search(r'\bvoid\s+'+re.escape(method)+r'\s*\(',test.read_text()):
        return {'status':'method_missing'}
    assert sha(get(JURL,'runtime',JAR))==JHASH
    jar=str(Path('cache/runtime')/JAR)
    out=Path('build/test')/str(i);out.mkdir(parents=True,exist_ok=True)
    env={'TZ':'America/Los_Angeles','PATH':os.environ['PATH'],'LANG':'C.UTF-8'}
    opts=dict(capture_output=True,env=env,timeout=40)
    c=subprocess.run(JAVAC+['-cp',jar,'-d',str(out),*sorted((d/'main').rglob('*.java')),test],**opts)
    save('audit/compile-'+str(i)+'.log',c.stdout+c.stderr)
    if c.returncode:return {'status':'compile_error'}
    p=subprocess.run(['java','-cp',str(out)+os.pathsep+jar,'junit.textui.TestRunner','-m',cls+'.'+method],**opts)
    data=p.stdout+p.stderr
    save('audit/run-'+str(i)+'.log',data)
    if p.returncode==0 and b'OK (1 test)' in data: state='passed'
    elif b'Tests run: 1' in data and error.split(':')[0].encode() in data:state='failure_matched'
    else:state='other_failure_or_error'
    return {'status':state,'returncode':p.returncode}

if __name__=='__main__':
    rows={}
    for i in range(1,11):
        t=time.perf_counter()
        rows[i]=check(i)
        rows[i]['seconds']=time.perf_counter()-t
        print(i,rows[i])
    save('audit/checks.json',rows)
