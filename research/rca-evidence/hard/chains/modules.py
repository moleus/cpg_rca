"""Location of the frozen numerical files, read-only source adapters and Deep modules."""

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = Path(os.environ.get("RCA_EVIDENCE", HERE.parents[1]))
HARD = LAB / "hard"
sys.path.insert(0, str(HARD / "coverage"))
from common import DEEP, FRESH, cohort, read, records, write

sys.path.insert(0, str(DEEP))
__all__ = ["DEEP", "FRESH", "HARD", "HERE", "cohort", "read", "records", "write"]
