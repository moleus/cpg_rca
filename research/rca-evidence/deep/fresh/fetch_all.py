import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apache"))
from fetch import fetch

for key in json.loads(Path("projects.json").read_text()):
    fetch(Path(sys.argv[1]), key)
