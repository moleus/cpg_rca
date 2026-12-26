import cProfile, gc, pstats, sys, time, os
sys.dont_write_bytecode = True; sys.path.insert(0, os.getcwd()); gc.disable()
from src.javagraph import reading, __main__ as M
def timed(cls, name):
    f = getattr(cls, name)
    def g(*a, **k):
        c = time.process_time(); r = f(*a, **k); print(f"   {name:24s} {time.process_time() - c:6.2f}", flush=True); return r
    setattr(cls, name, g)
from src.javagraph.logs import LogIndex
from src.javagraph.pruning import Pruning
from src.javagraph.ranking import Candidates
from src.javagraph.walk import Walk
for c, ns in ((LogIndex, ["__init__", "ran_and_absent"]), (Pruning, ["__init__", "may_have_run"]), (Candidates, ["__init__", "text", "form", "named_in_failing_method", "near_logs", "distances", "calls_to_logs"]), (Walk, ["__init__", "forgotten"]), (M, ["read_project", "Graph", "load_models", "scores", "observe"])):
    for n in ns: timed(c, n)
if __name__ == "__main__":
    c = time.process_time(); a = M.Analysis(sys.argv[1], "/tmp/kafka.log"); print("analysis", time.process_time() - c)
    c = time.process_time(); rows = a.rows(3); print("rows", time.process_time() - c)
