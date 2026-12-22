"""Stage the same invocation tracker and BFS as Alternatives, no new root selection."""
from pathlib import Path
import subprocess
import sys


def build(dest):
    dest.mkdir(exist_ok=False,parents=True)
    src=[]
    for name in ("VariableGraph","Whole","Coverage","VariableCoverage","Alternatives"):
        original=Path("runtime" if name=="VariableGraph" else "whole",name+".java")
        code=original.read_text()
        assert code.count("final class "+name+" extends ")==1
        code=code.replace("final class "+name+" extends ","class "+name+" extends ")
        if name=="Whole":
            assert code.count("new Whole(")==1
            code=code.replace("new Whole(","new Alternatives(")
            tag='        outStream.println("D'
            assert code.count(tag)==1
            code=code.replace(tag,"        ReturnAudit.run((Alternatives)this);\n"+tag)
        if name=="Alternatives":
            # Use original inventory and output. Coordinates of frame pairs are
            # irrelevant because this replay must keep the original roots.
            code=code[:code.index("    @Override void inventory")]+code[code.index("    void candidate"):]
            code=code[:code.index("    void walk(int channel")]+"""
    final Map<Integer,Integer> siteByEdge=new HashMap<>();
}
"""
            for a,b in (
                ("if(before==rev.count)return;",'if(before==rev.count)return; if(label.equals("argument") || label.equals("return"))siteByEdge.put(rev.count,site);'),
                ("boolean values,boolean consistent) {\n            parent=", "boolean values,boolean consistent,boolean noStore) {\n            parent="),
                ("int bit=transition(",'if(noStore && (rev.rel[e].equals("load") || rev.rel[e].equals("store")))continue; int bit=transition(')):
                assert code.count(a)==1
                code=code.replace(a,b)
        target=dest/original.name
        target.write_text(code)
        src.append(target)
    src.extend(Path("whole",f+".java") for f in ("Extra","LoopLinks","Detail","Placebo","ReturnAudit"))
    subprocess.run(["javac","-proc:none","-cp",dest,"-d",dest,*src],check=True)


if __name__=="__main__":
    assert __debug__
    build(Path(sys.argv[1]))
