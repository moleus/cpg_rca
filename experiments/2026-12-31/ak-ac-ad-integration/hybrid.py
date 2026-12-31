"""Install the local experimental overlay in scratch space only."""
from pathlib import Path
import shutil
import sys
from prepare import HERE, apply

work = Path(sys.argv[1]).resolve()
shutil.copytree(work / "ac", work / "hybrid")
apply(work / "hybrid", HERE / "hybrid.patch")
