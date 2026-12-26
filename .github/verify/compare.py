"""Temporary: python compare.py OLD NEW [names of the bugs that differ go to this file]. Old tables against old or new ones; costs above the limit 40 count as 40."""
import collections, glob, os, sys
import numpy as np
a, b, *out = sys.argv[1:]
NAMES = {"t": "text", "u": "failing_method", "s": "form", "y": "is_cause", "hard": "is_hard", "size": "letters", "production": "in_production", "p_10": "logs_10",
         "p_30": "logs_30", "l_10": "calls_to_logs_10", "l_30": "calls_to_logs_30", "g_all": "distance_all", "g_logs10": "distance_10", "g_logs30": "distance_30",
         "in_logs10": "in_kept_10", "in_logs30": "in_kept_30", "in_lines10": "in_no_absent_10", "in_lines30": "in_no_absent_30"}
def clipped(g):
    g = np.minimum(np.asarray(g, float), 40); nearest = g[:, :2].min(1)
    g[:, 4] = np.searchsorted(np.sort(nearest), nearest) / len(g) * 100
    return g.astype(np.float32)
bad, far, differ, n = collections.Counter(), 0, {}, 0
for f in sorted(glob.glob(a + "/**/*.npz", recursive=True)):
    name = os.path.basename(f)[:-4]; found = glob.glob(f"{b}/**/{name}.npz", recursive=True)
    if not found: differ[name] = "missing"; continue
    x, y, n = np.load(f), np.load(found[0]), n + 1
    for o, w in NAMES.items():
        p, q = x[o], y[w if w in y.files else o]
        if o.startswith("g_") and p.shape == q.shape:
            far += bool((p != q).any()); p, q = clipped(p), clipped(q)
        if p.shape != q.shape or (p != q).any():
            d = np.argwhere(p != q) if p.shape == q.shape else np.zeros((0, 2))
            size = float(np.abs(np.asarray(p, float) - np.asarray(q, float)).max()) if len(d) else "shape"
            bad[w] += 1; differ.setdefault(name, []).append((w, len(d), size, sorted(set(d[:, 1].tolist())) if d.shape[1] == 2 else ""))
print(n, "bugs;", len(differ), "differ:", dict(bad) or "none", "; distance tables that differ before the cut at 40:", far)
for name, d in sorted(differ.items()): print("  ", name, d)
if out: open(out[0], "w").write(" ".join(sorted(differ)))
