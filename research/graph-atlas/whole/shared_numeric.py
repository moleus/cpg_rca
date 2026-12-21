"""Build the separate control visitor in private scratch, preserving the initial rule."""
import os
import subprocess
from pathlib import Path


def build():
    dest = Path(os.environ["SHARED_CLASSES"])
    dest.mkdir(exist_ok=True)
    src = Path(__file__).with_name("LineDiagnostics.java")
    s = src.read_text()
    start = s.index('        String expected="";',s.index('void checkParser('))
    stop = s.index('    }\n    @Override public Void visitMethodInvocation',start)
    temp = dest/src.name
    temp.write_text(s[:start]+'        SharedNumeric.visit(this,node,id,actual);\n'+s[stop:])
    cp = os.pathsep.join(os.environ[k] for k in ("WHOLE_CLASSES","DIAGNOSTIC_CLASSES"))
    subprocess.run(["javac","-proc:none","-cp",cp,"-d",dest,temp,src.with_name("SharedNumeric.java")],check=True)


if __name__=="__main__":
    build()
