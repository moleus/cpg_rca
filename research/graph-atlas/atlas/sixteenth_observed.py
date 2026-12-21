"""Restrict the prospective scorer to approved message channels and cohort IDs."""

import csv
import os
from pathlib import Path

from whole.body_signal import observe
from .failure_signals import recover
from .ninth import descriptions, expected, save_json, wave


def prepare():
    assert __debug__ and wave == "sixteenth"
    with Path("whole/results/sixteenth/eligibility.csv").open() as stream:
        flags = [(r["issue"], r["primary"]) for r in csv.DictReader(stream)]
    assert len(flags) == len(dict(flags)) == expected
    keys = [k for k, flag in flags if flag == "1"]
    if not keys:
        raise ValueError("Empty primary cohort, no prediction experiment")
    text = descriptions()
    channels = {}
    for k, (logs, headers, frames) in zip(keys, observe([text[k] for k in keys]), strict=True):
        assert logs
        channels[k] = dict(logs=logs, headers=headers, frames=frames, extra=recover(text[k], logs))
    save_json(Path(os.environ["BODY_CACHE"]) / "sixteenth-observed.gz", channels)


if __name__ == "__main__":
    prepare()
