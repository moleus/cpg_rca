"""Populate the original chronology code with the independent project roots."""

import sys
import bootstrap
import revisions

if __name__ == "__main__":
    if "--fetch" in sys.argv:
        revisions.fetch([c["key"] for c in bootstrap.inputs.cases()])
    revisions.summarize()
