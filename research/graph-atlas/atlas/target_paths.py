import re
from pathlib import Path

LEGACY = frozenset(
    Path(__file__).with_name("legacy-production.txt").read_text().splitlines()
)


def production_for(wave, original):
    if wave in LEGACY:
        return original

    def product(path):
        if "/src/it/" in "/" + path:
            return False
        if wave != "thirteenth" and re.search(r"(?:^|/)tck\d*/src/java/", path):
            return False
        return original(path)

    return product
