import json
from pathlib import Path

additional = json.loads(Path("reserve.json").read_text())
reserve_projects = [p for p, sha in additional.values()]


def collection(name):
    return (
        "reserve"
        if name in reserve_projects or name in ("reserve", "systems", "storage")
        else "external"
    )
