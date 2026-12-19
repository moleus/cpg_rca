import json, hashlib, subprocess
from pathlib import Path

for item in json.load(open("inputs.json")):
    url = item["url"]
    path = Path(url.split("/")[-2] + ".parquet")
    if not path.exists():
        subprocess.run(
            ["curl", "-fsSL", "--retry", "3", url, "-o", str(path)], check=True
        )
    assert hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"]
