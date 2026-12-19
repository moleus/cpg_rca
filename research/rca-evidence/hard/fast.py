"""Optional locally compiled accelerator for validated, non-executable JSON models."""

from common_h import TEMP, HERE
import subprocess, ctypes
from functools import lru_cache
import numpy as np


@lru_cache(maxsize=1)
def compiler():
    path = TEMP / "predict.so"
    subprocess.run(
        [
            "g++",
            "-std=c++17",
            "-O3",
            "-shared",
            "-fPIC",
            str(HERE / "forest.cpp"),
            "-o",
            str(path),
        ],
        check=True,
    )
    lib = ctypes.CDLL(str(path))
    f = lib.apply_forest
    f.argtypes = [ctypes.c_int] * 3 + [ctypes.c_void_p] * 3
    f.restype = None
    return f


def score(model, x):
    base, trees = model
    x = np.ascontiguousarray(x, dtype=np.float32)
    y = np.full(len(x), base, dtype=np.float64)
    forest = np.zeros((len(trees), 64, 4), dtype=np.float64)
    for j, tree in enumerate(trees):
        if not 0 < len(tree) <= 64:
            raise ValueError("tree size")
        for i, node in enumerate(tree):
            if len(node) == 1:
                forest[j, i] = [-1, node[0], 0, 0]
            else:
                col, cut, a, b = node
                if not all(isinstance(z, int) for z in [a, b, col]) or not (
                    0 <= col < x.shape[1] and i < a < len(tree) and i < b < len(tree)
                ):
                    raise ValueError("tree index")
                forest[j, i] = node
    compiler()(
        len(x), x.shape[1], len(trees), forest.ctypes.data, x.ctypes.data, y.ctypes.data
    )
    return np.round(y, 9) + 100
