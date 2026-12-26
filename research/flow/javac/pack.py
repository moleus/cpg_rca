"""Pack the sources of a project for check.py, as one bug without a failure.

python pack.py OUT.zip NAME ROOT ...      every .java below each ROOT, named from ROOT"""

import hashlib
import json
import sys
import zipfile
from pathlib import Path

out, name, *roots = sys.argv[1:]
files = []
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    seen = set()
    for root in map(Path, roots):
        for f in sorted(root.rglob("*.java")):
            data = f.read_bytes()
            sha = hashlib.sha1(data).hexdigest()
            if sha not in seen:
                seen.add(sha)
                z.writestr("blobs/" + sha, data)
            files.append((f.relative_to(root).as_posix(), sha))
    z.writestr(f"bugs/{name}.json", json.dumps({"stack": [], "trigger": ["", ""], "methods": [], "truth": [], "ran": [], "edges": [], "files": files}))
print(name, len(files), "files")
