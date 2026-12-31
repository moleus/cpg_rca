"""Linux process CPU samples inside the loader, never part of paired timings."""
from collections import Counter
import json
from pathlib import Path
import signal
import sys
import time

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import builder

inclusive, leaf = Counter(), Counter()
out = Path(sys.argv[3])
interval = .011


def report():
    return dict(samples=leaf.total(), interval_sec=interval,
                inclusive=dict(inclusive.most_common(45)), leaf=dict(leaf.most_common(25)))


def sample(signum, frame):
    stack = []
    while frame:
        code = frame.f_code
        stack.append(f"{frame.f_globals.get('__name__')}.{code.co_qualname}:{code.co_firstlineno}")
        if code is builder.load_cpg.__code__:
            break
        frame = frame.f_back
    leaf[stack[0]] += 1
    inclusive.update(sorted(set(stack)))
    if leaf.total() % 1000 == 0:
        out.with_suffix(".progress").write_text(json.dumps(report(), indent=2))


signal.signal(signal.SIGPROF, sample)
t = time.process_time()
signal.setitimer(signal.ITIMER_PROF, interval, interval)
g = builder.load_cpg(Path(sys.argv[2]))
signal.setitimer(signal.ITIMER_PROF, 0)
out.write_text(json.dumps(dict(report(), cpu_seconds=round(time.process_time()-t, 6),
                               nodes=len(g), edges=g.number_of_edges()), indent=2)+"\n")
