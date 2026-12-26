"""The 20 reference bugs at every commit of the corrections: which commit changes which bug. Saves REFERENCE.json of the last one."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

commits = subprocess.run(["git", "log", "--reverse", "--format=%H %s", "d89a8af..HEAD", "--", "src"], capture_output=True, text=True, check=True).stdout.split("\n")
commits = [("d89a8afcfef9ec57104d4c18f1a3878559a7bfaf", "before")] + [tuple(c.split(" ", 1)) for c in commits if c]
file = Path("benchmarks/defects4j/REFERENCE.json")
kept, last = file.read_text(), None
Path("out").mkdir(exist_ok=True)
for sha, title in commits:
    subprocess.run(["git", "checkout", "-q", sha, "--", "src"], check=True)
    subprocess.run("python -m benchmarks.defects4j.reference save packs/*/*.zip", shell=True, check=True)
    found = json.loads(file.read_text())
    shutil.copy(file, "out/%s.json" % sha[:7])
    print("==", sha[:7], title, flush=True)
    if last is None:
        print("   against the committed reference: different bugs", sorted(b for b in found if found[b] != json.loads(kept)[b]))
    else:
        for bug in sorted(found):
            if found[bug] != last[bug]:
                print("  ", bug, {k: (last[bug][k], v) if not k.endswith("sha") else "differs" for k, v in found[bug].items() if v != last[bug][k]})
    last = found
shutil.copy(file, "out/REFERENCE.json")
