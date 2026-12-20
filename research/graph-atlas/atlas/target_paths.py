from pathlib import Path

LEGACY = frozenset(
    Path(__file__).with_name("legacy-production.txt").read_text().splitlines()
)


def production_for(wave, original):
    if wave in LEGACY:
        return original
    return lambda path: "/src/it/" not in "/" + path and original(path)
