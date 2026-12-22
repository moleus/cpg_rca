"""Add read-only controls to a fresh temporary copy after the unchanged PathMass call."""
from pathlib import Path
import subprocess
import sys
from stage_mass_replay import build


def main(dest,cp,census):
    build(dest,cp,census)
    src=dest/"Whole.java"
    original=src.read_text()
    assert original.count("            PathMass.run(g);")==1
    src.write_text(original.replace("            PathMass.run(g);",
                                    "            PathMass.run(g);\n            MassObserver.run(g,parsed);"))
    subprocess.run(["javac","-proc:none","-cp",cp,"-d",dest,src,"whole/PathMass.java",
                    "whole/CollectionOrigins.java","whole/MassObserver.java"],check=True)


if __name__=="__main__":
    assert __debug__ and sys.argv[3] in ("plain","census")
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]=="census")
