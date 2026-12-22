"""Compose stage_mass.pl with the archived variable census, only in scratch."""
import subprocess
import sys
from pathlib import Path


def build(dest,original,census):
    dest.mkdir(parents=True,exist_ok=False)
    subprocess.run(["perl","atlas/stage_mass.pl",dest],check=True)
    file=dest/"Whole.java"
    if census:
        code=file.read_text()
        for source,target in (("public final class Whole extends ","public class Whole extends "),
                              ("new Whole(","new VariableCoverage(")):
            assert code.count(source)==1
            code=code.replace(source,target)
        file.write_text(code)
    subprocess.run(["javac","-proc:none","-cp",original,"-d",dest,file,
                    "whole/PathMass.java","whole/PathMassTest.java"],check=True)


if __name__=="__main__":
    assert __debug__ and sys.argv[3] in ("plain","census")
    build(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3]=="census")
