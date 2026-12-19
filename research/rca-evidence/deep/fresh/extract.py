"""Use identical code for AST, symbol tables, message search and routing."""

import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

from bootstrap import TMP, repos

if __name__ == "__main__":
    if len(sys.argv) > 1:
        import match
        import routing
        import symbols

        r = sys.argv[1]
        if not (TMP / (r + ".symbols")).exists():
            symbols.build(r)
        match.run(r)
        routing.run(r)
    else:
        import index_java

        for repo in repos:
            with ProcessPoolExecutor(int(os.environ.get("WORKERS", "3"))) as pool:
                index_java.build_index(repo, pool)
            subprocess.run([sys.executable, "-u", __file__, repo], check=True)
        import labels

        labels.main()
