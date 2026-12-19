"""Use the frozen protocol from the parent directory in a separate workspace."""

import json
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
assert Path.cwd() == BASE, "run from deep/fresh"
sys.path.insert(0, str(BASE.parent))
ROOT = Path(os.environ.get("RCA_NEW", "/tmp/fresh"))
os.environ["RCA_DEEP"] = str(ROOT / "work")
import inputs  # noqa: E402

inputs.HERE = inputs.BASE = BASE
repos = list(json.loads(Path("projects.json").read_text()).values())
inputs.ROOTS = {repo: ROOT for repo in repos}
TMP = inputs.TMP
if __name__ == "__main__":
    import views

    logs = inputs.logs()
    (TMP / "logs.json").write_text(json.dumps(logs))
    (TMP / "rewound.json").write_text("{}")
    print(len(logs), sum(map(len, logs.values())), flush=True)
    views.make()
