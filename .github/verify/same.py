import sys, glob, os, collections, numpy as np
a, b = sys.argv[1:3]
bad = collections.Counter()
for f in sorted(glob.glob(a + "/*.npz")):
    x, y = np.load(f), np.load(b + "/" + os.path.basename(f))
    for k in x.files:
        if x[k].shape != y[k].shape or (x[k] != y[k]).any():
            bad[k] += 1
            print(os.path.basename(f), k, int((x[k] != y[k]).sum()), "max", float(np.abs(np.asarray(x[k], float) - np.asarray(y[k], float)).max()))
print("differ:", dict(bad) or "none")
