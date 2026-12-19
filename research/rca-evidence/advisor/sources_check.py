"""Resolve a short reading list against Crossref, without submitting any case data."""

from common_a import write
import subprocess, json


def data(url):
    return json.loads(
        subprocess.check_output(
            [
                "curl",
                "-fsSL",
                "--max-time",
                "20",
                "https://api.crossref.org/works" + url,
            ]
        )
    )["message"]


def run():
    out = []
    for doi in [
        "10.1145/157709.157715",
        "10.1145/3194164.3194178",
        "10.1007/978-1-4471-3675-0",
        "10.1214/aos/1176343003",
        "10.1007/BF00116037",
        "10.1137/070710111",
        "10.1109/SP.2014.44",
        "10.1145/3133956.3134015",
        "10.1109/tse.2014.2363469",
        "10.1145/1961296.1950369",
        "10.1145/1571941.1572114",
        "10.1109/tii.2017.2670146",
        "10.1109/SFCS.1977.32",
        "10.1145/3180155.3180183",
    ]:
        r = data("/" + doi)
        print(doi, r["title"][0], flush=True)
        out.append(
            dict(
                first_author="Pickands III"
                if doi.endswith("1176343003")
                else r["author"][0].get("family", ""),
                year=r["published"]["date-parts"][0][0],
                title=r["title"][0],
                url="https://doi.org/" + r["DOI"],
            )
        )
    write("sources.csv", out)


if __name__ == "__main__":
    run()
