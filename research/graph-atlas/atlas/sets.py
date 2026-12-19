import json
from pathlib import Path

additional = json.loads(Path("reserve.json").read_text())
reserve_projects = [p for p, sha in additional.values()]


later = json.loads(Path("next.json").read_text())
later_projects = [p for p, sha in later.values()]


def collection(name):
    if name in later_projects or name in ("next", "batch", "services"):
        return "next"
    return (
        "reserve"
        if name in reserve_projects or name in ("reserve", "systems", "storage")
        else "external"
    )
