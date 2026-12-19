import json
from pathlib import Path

additional = json.loads(Path("reserve.json").read_text())
reserve_projects = [p for p, sha in additional.values()]


later = json.loads(Path("next.json").read_text())
later_projects = [p for p, sha in later.values()]


fourth = json.loads(Path("fourth.json").read_text())
fourth_projects = [p for p, sha in fourth.values()]


fifth = json.loads(Path("fifth.json").read_text())
fifth_projects = [p for p, sha in fifth.values()]


sixth = json.loads(Path("sixth.json").read_text())
sixth_projects = [p for p, sha in sixth.values()]


def collection(name):
    if name in sixth_projects or name in ("sixth", "libraries", "containers"):
        return "sixth"
    if name in fifth_projects or name in ("fifth", "content", "infra", "related"):
        return "fifth"
    if name in fourth_projects or name in ("fourth", "dataapps", "frameworks"):
        return "fourth"
    if name in later_projects or name in ("next", "batch", "services"):
        return "next"
    return (
        "reserve"
        if name in reserve_projects or name in ("reserve", "systems", "storage")
        else "external"
    )
