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


seventh = json.loads(Path("seventh.json").read_text())
seventh_projects = [p for p, sha in seventh.values()]

eighth = json.loads(Path("eighth.json").read_text())
eighth_projects = list(dict.fromkeys(p for p, sha in eighth.values()))
ninth = json.loads(Path("ninth.json").read_text())
ninth_projects = list(dict.fromkeys(p for p, sha in ninth.values()))
tenth = json.loads(Path("tenth.json").read_text())
tenth_projects = list(dict.fromkeys(p for p, sha in tenth.values()))
eleventh = json.loads(Path("eleventh.json").read_text())
eleventh_projects = list(dict.fromkeys(p for p, sha in eleventh.values()))
twelfth = json.loads(Path("twelfth.json").read_text())
twelfth_projects = list(dict.fromkeys(p for p, sha in twelfth.values()))
thirteenth = json.loads(Path("thirteenth.json").read_text())
thirteenth_projects = list(dict.fromkeys(p for p, sha in thirteenth.values()))
fourteenth = json.loads(Path("fourteenth.json").read_text())
fifteenth = json.loads(Path("fifteenth.json").read_text())
sixteenth = json.loads(Path("sixteenth.json").read_text())
seventeenth = json.loads(Path("seventeenth.json").read_text())
eighteenth = json.loads(Path("eighteenth.json").read_text())
prospective = {
    "ninth": ninth_projects, "tenth": tenth_projects, "eleventh": eleventh_projects,
    "twelfth": twelfth_projects,
    "thirteenth": thirteenth_projects,
    "fourteenth": list(dict.fromkeys(p for p, sha in fourteenth.values())),
    "fifteenth": list(dict.fromkeys(p for p, sha in fifteenth.values())),
    "sixteenth": list(dict.fromkeys(p for p, sha in sixteenth.values())),
    "seventeenth": list(dict.fromkeys(p for p, sha in seventeenth.values())),
    "eighteenth": list(dict.fromkeys(p for p, sha in eighteenth.values())),
}

datasets = {
    "reserve": additional,
    "next": later,
    "fourth": fourth,
    "fifth": fifth,
    "sixth": sixth,
    "seventh": seventh,
    "eighth": eighth,
    "ninth": ninth,
    "tenth": tenth,
    "eleventh": eleventh,
    "twelfth": twelfth,
    "thirteenth": thirteenth,
    "fourteenth": fourteenth,
    "fifteenth": fifteenth,
    "sixteenth": sixteenth,
    "seventeenth": seventeenth,
    "eighteenth": eighteenth,
}


def predecessors(dataset):
    names = list(datasets)
    return names[: names.index(dataset)] if dataset in datasets else []


def collection(name):
    for group, projects in prospective.items():
        if name == group or name in projects:
            return group
    if name in eighth_projects or name in ("eighth", "analytics", "applications"):
        return "eighth"
    if name in seventh_projects or name in ("seventh", "engines", "tooling"):
        return "seventh"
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
