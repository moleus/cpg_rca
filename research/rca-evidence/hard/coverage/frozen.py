"""Use original resolution and dataflow functions on read-only databases."""

import os
import sys

from common import DEEP, connect, tree

sys.path.insert(0, str(DEEP))
os.environ.setdefault("RCA_DEEP", str(DEEP))
from routing import Resolver


class Frozen(Resolver):
    def __init__(self, case):
        self.repo = case["repo"]
        self.con = connect(case)
        self.index = connect(case, "symbols")
        self.bid = {sha: i for i, sha in self.index.execute("select i,sha from id")}

    def snapshot(self, case):
        self.select(dict(enumerate(tree(case))))

    def close(self):
        for f in (self.local, self.blob, self.hits):
            f.cache_clear()
        self.con.close()
        self.index.close()
