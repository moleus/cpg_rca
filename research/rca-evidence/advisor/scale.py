"""Reproducible-size benchmarks. Durations depend on the machine and other jobs."""

import time, itertools, tracemalloc, statistics, random, gc
from common_a import write
from fsm_lab import seq, either, Machine, build, Ngram, learners


def measure(factory, sample, n):
    first = factory()
    assert callable(first)
    times = []
    cpu = []
    for rep in range(7):
        a, b = time.perf_counter_ns(), time.process_time_ns()
        pred = factory()
        times.append((time.perf_counter_ns() - a) / 1000)
        cpu.append((time.process_time_ns() - b) / 1000)
        del pred
    gc.collect()
    tracemalloc.start()
    pred = factory()
    keep, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    timings = []
    for rep in range(5):
        a = time.process_time_ns()
        for i in range(n):
            pred(sample[i % len(sample)])
        timings.append((time.process_time_ns() - a) / (n * 1000))
    return dict(
        wall_us=round(statistics.median(times), 2),
        cpu_us=round(statistics.median(cpu), 2),
        query_cpu_us=round(statistics.median(timings), 3),
        retained_bytes=keep,
        peak_bytes=peak,
    )


def main():
    rows = []
    quality = []
    w = [
        tuple(x)
        for x in itertools.product(*[a + b for a, b in zip("abcdefgh", "ABCDEFGH")])
    ]
    random.Random(72).shuffle(w)
    p = seq(*(either(a, b) for a, b in zip("abcdefgh", "ABCDEFGH")))
    for count in (32, 128, 512, 2048, 8192):
        data = [w[i % len(w)] for i in range(count)]
        for model, f in [
            ("exact", lambda: set(data).__contains__),
            ("bigram", lambda: Ngram(data, 2).accept),
            ("trigram", lambda: Ngram(data, 3).accept),
            ("fsm", lambda: Machine(build(p)).accept),
        ]:
            rows.append(
                dict(axis="training", value=count, model=model, **measure(f, w, 2048))
            )
    for sites in (8, 32, 128, 512):
        program = seq(*(str(i) for i in range(sites)))
        sample = [tuple(program[1:])]
        rows.append(
            dict(
                axis="sites",
                value=sites,
                model="fsm",
                **measure(
                    lambda: Machine(build(program)).accept, sample, 8192 // sites
                ),
            )
        )
    # Cache invalidation for independent methods. No cross-method dependencies in this fixture.
    for num in (1, 8, 64):
        programs = [seq(*(str(i) for i in range(16))) for x in range(num)]
        cached = [Machine(build(pp)) for pp in programs]
        programs[-1][-1] = "changed"

        def change(reuse):
            models = (
                cached[:-1] + [Machine(build(programs[-1]))]
                if reuse
                else [Machine(build(pp)) for pp in programs]
            )
            return lambda word: models[-1].accept(word)

        for tag in [True, False]:
            assert change(tag)(tuple(programs[-1][1:])) and not change(tag)(
                tuple(str(i) for i in range(16))
            )
            rows.append(
                dict(
                    axis="methods",
                    value=num,
                    model="reuse" if tag else "rebuild",
                    **measure(lambda: change(tag), [tuple(programs[-1][1:])], 256),
                )
            )
    write("scale.csv", rows)
    # Fixed training volume: alter support, then randomly censor exactly k out of 8 positions per training example.
    m = Machine(build(p))
    for distinct in [1, 4, 16, 64, 128, 256]:
        for missing in [0, 1, 2, 4]:
            for seed in range(10):
                rng = random.Random(seed)
                support = rng.sample(w, distinct)
                data = []
                for i in range(256):
                    cut = set(rng.sample(range(8), missing))
                    data.append(
                        tuple(
                            a
                            for j, a in enumerate(support[i % distinct])
                            if j not in cut
                        )
                    )
                for name, pred in {**learners(data), "fsm": m.accept}.items():
                    ok = [x for x in w if pred(x)]
                    unseen = set(w) - set(support)
                    neg = [x[:3] + x[4:] for x in w]
                    quality.append(
                        dict(
                            seed=seed,
                            distinct=distinct,
                            missing=missing,
                            observed=len(set(data)),
                            model=name,
                            valid=len(w),
                            tp=len(ok),
                            unseen=len(unseen),
                            novel_tp=len(set(ok) & unseen),
                            invalid=len(neg),
                            fp=sum(map(pred, neg)),
                        )
                    )
    write("diversity.csv", quality)


if __name__ == "__main__":
    main()
