from .learn import load, fit
from .archive import write
from threadpoolctl import threadpool_limits
import numpy as np


def main():
    train = load("kafka")
    test = load("zookeeper") + load("flink")
    results = []
    for seed in range(10):
        rng = np.random.default_rng(seed)
        shuffled = [(k, ids, x, rng.permutation(y)) for k, ids, x, y in train]
        for r in fit(shuffled, test):
            r.pop("top")
            results.append(dict(seed=seed, **r))
    write("negative", results)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
