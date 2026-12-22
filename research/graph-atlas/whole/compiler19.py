"""Build the JDK 21.0.13+9 local attribution fallback in scratch only."""
import hashlib
from pathlib import Path
import subprocess as sp
import sys

URL="https://raw.githubusercontent.com/openjdk/jdk21u/jdk-21.0.13%2B9/src/jdk.compiler/share/classes/com/sun/tools/javac/comp/MemberEnter.java"
SOURCE="3feb42f90bbcb9eb178a8b8df67294a84eda4d7548c65220fc68c796b8c9dcad"


def build(root):
    root.mkdir(exist_ok=True,parents=True)
    data=(root/"MemberEnter.java").read_bytes() if (root/"MemberEnter.java").exists() else sp.check_output(["curl","-fsSL",URL])
    assert hashlib.sha256(data).hexdigest()==SOURCE
    src=root/"compiler-src"
    src.mkdir(exist_ok=True)
    path=src/"MemberEnter.java"
    test="if (TreeInfo.isEnumInit(tree)) {"
    assert data.decode().count(test)==1
    # Attribute a damaged non-enum declaration via the existing ordinary branch.
    path.write_text(data.decode().replace(test,'''if (TreeInfo.isEnumInit(tree) && (localEnv.enclClass.sym.flags() & ENUM) == 0) {
                System.err.println("NONENUM_RETRY " + localEnv.toplevel.sourcefile.getName() + " " + tree.pos);
            }
            if (TreeInfo.isEnumInit(tree) && (localEnv.enclClass.sym.flags() & ENUM) != 0) {'''))
    dest=root/"member-fix"
    sp.run(["javac","-proc:none","--patch-module","jdk.compiler="+str(src),"-d",dest,path],check=True)
    rel=Path("com/sun/tools/javac/comp/MemberEnter.class")
    patch=root/"enum"/rel
    patch.parent.mkdir(parents=True,exist_ok=True)
    data=(dest/rel).read_bytes()
    assert hashlib.sha256(data).hexdigest()=="70e6061f6881b56bdad48b6c819550fa20a5707f6ab4ba6a54f14d380fb3baad"
    if not patch.exists():
        patch.write_bytes(data)
    assert patch.read_bytes()==data and list((root/"enum").rglob("*.class"))==[patch]
    for p in sorted(dest.rglob("*.class")):
        print(hashlib.sha256(p.read_bytes()).hexdigest(),str(p.relative_to(dest)))


if __name__=="__main__":
    assert __debug__
    build(Path(sys.argv[1]))
