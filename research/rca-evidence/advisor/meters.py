"""Measure thread CPU and allocated bytes on the four reviewed pre-fix methods."""

from common_a import AD, read, write, by
from runtime.run import run, generate, JVM
from pathlib import Path
import tempfile, os, sys, shutil, statistics as st, csv


def execute():
    java = shutil.which("java")
    rows = []
    with tempfile.TemporaryDirectory() as d:
        work = Path(d)
        env = dict(
            PATH=os.environ["PATH"],
            HOME=d,
            TMPDIR=d,
            LANG="C.UTF-8",
            GIT_NO_LAZY_FETCH="1",
            GIT_ALLOW_PROTOCOL="none",
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_NO_REPLACE_OBJECTS="1",
            GIT_TERMINAL_PROMPT="0",
        )
        files = generate(work, env, Path(os.environ.get("HARD_DATA", "/tmp")))
        run(
            work,
            env,
            java,
            *JVM,
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-cp",
            d,
            "-d",
            d,
            *files,
            AD / "Meter.java",
        )
        for seed in range(8):
            lines = (
                run(
                    work,
                    env,
                    java,
                    *JVM,
                    "-Xbatch",
                    "--limit-modules=java.base,java.management,jdk.management",
                    "-cp",
                    d,
                    "Meter",
                    str(seed),
                )
                .decode()
                .splitlines()
            )
            assert len(lines) == 480
            rows.extend(
                dict(fork=seed, **r)
                for r in csv.DictReader(
                    lines, fieldnames="issue fraction label n cpu_ns allocated".split()
                )
            )
            print(seed, len(rows), flush=True)
    write("meter_rows.csv", rows)


def summary():
    out = []
    for issue, rs in by(read("meter_rows.csv"), "issue").items():
        for fraction, rr in sorted(by(rs, "fraction").items()):
            for key in ["cpu_ns", "allocated"]:
                train = [r for r in rr if int(r["fork"]) < 2]
                m0, m1 = [
                    st.median(float(r[key]) for r in train if r["label"] == lab)
                    for lab in ["0", "1"]
                ]
                scores = []
                for seed in range(2, 8):
                    test = [r for r in rr if int(r["fork"]) == seed]
                    assert len(test) == 40
                    scores.append(
                        sum(
                            ((float(r[key]) - (m0 + m1) / 2) * (m1 - m0) > 0)
                            == bool(int(r["label"]))
                            for r in test
                        )
                    )
                out.append(
                    dict(
                        issue=issue,
                        fraction=fraction,
                        metric=key,
                        train_0=m0,
                        train_1=m1,
                        test=240,
                        correct=sum(scores),
                        accuracy=round(sum(scores) / 240, 4),
                        min_fork=min(scores) / 40,
                        max_fork=max(scores) / 40,
                    )
                )
    write("meters.csv", out)


if __name__ == "__main__":
    if "--build" in sys.argv:
        execute()
    summary()
