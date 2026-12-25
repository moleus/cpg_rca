"""Record the programs of ../cases: python cases.py TOOLS OUT PART/PARTS [PROGRAMS_DIR]"""

import json
import re
import subprocess
import sys
from pathlib import Path

import record

ASM = [x for p in ("", ".tree", ".commons") for x in ("--add-exports", f"java.base/jdk.internal.org.objectweb.asm{p}=ALL-UNNAMED")]


def main():
    tools, out = Path(sys.argv[1]), Path(sys.argv[2])
    part, parts = map(int, sys.argv[3].split("/"))
    home = Path(sys.argv[4]) if len(sys.argv) > 4 else Path(__file__).parent.parent / "cases"
    for d in [x for x in sorted(home.iterdir()) if x.is_dir()][part::parts]:
        o = out / d.name
        o.mkdir(parents=True, exist_ok=True)
        files = sorted(d.rglob("*.java"))
        main_file = next(f for f in files if "static void main(" in f.read_text())
        package = re.search(r"^package\s+([\w.]+);", main_file.read_text(), re.M)
        name = (package.group(1) + "." if package else "") + main_file.stem
        run = lambda *a: subprocess.run([str(x) for x in a], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        steps = [run("javac", "-nowarn", "-g", "-XDstringConcat=inline", "--release", "17", "-d", o / "c", *files),
                 run("java", *ASM, "-cp", tools / "tool", "Instrument", "data", o / "i", o / "table", f"P:{o / 'c'}"),
                 run("java", f"-Xbootclasspath/a:{tools / 'boot.jar'}", "-cp", f"{o / 'i'}:{tools / 'driver'}", "RunMain", name, o / "out")]
        run = record.output(o / "out")
        if run is None:
            print("BROKEN", d.name, [s.stdout[-300:] for s in steps])
            continue
        rows, source, weak = record.table(o / "table")
        (o / "record.json").write_text(json.dumps({"dir": str(d.resolve()), "files": [str(f.relative_to(d)) for f in files], "source": source, "rows": record.used(rows, run), "weak": weak,
                                                   "calls": run["calls"], "data": run["data"], "via": run["via"]}))


if __name__ == "__main__":
    main()
