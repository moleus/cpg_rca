"""Use RUN separate from the original carrier experiments. Run from graph-atlas."""

import os
import subprocess
import sys
from pathlib import Path

from atlas import element_paths as ep


def build():
    ep.work.mkdir(exist_ok=True, parents=True)
    ep.overlay.build(carriers=True)
    classes = Path(os.environ["WHOLE_CLASSES"])
    whole = classes / "Whole.java"
    body = whole.read_text()
    assert body.count("new Carriers(task,seeds,out,dump)") == 1
    whole.write_text(
        body.replace(
            "new Carriers(task,seeds,out,dump)", "new Chain(task,seeds,out,dump)"
        )
    )
    carriers = classes / "Carriers.java"
    body = Path("runtime/Carriers.java").read_text()
    assert body.count("final class Carriers") == 1
    carriers.write_text(body.replace("final class Carriers", "class Carriers"))
    subprocess.run(
        [
            "java",
            "-XX:ActiveProcessorCount=1",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            classes,
            "-d",
            classes,
            whole,
            carriers,
            "whole/Chain.java",
        ],
        check=True,
    )


if __name__ == "__main__":
    assert len(sys.argv) == 2 and Path(os.environ["RUN"]).name == "chains"
    build()
    ep.probes()
    ep.run()
    ep.evaluate()
