"""Control the default separately from the changed assignment on two calls."""

import csv
import hashlib
import itertools
import subprocess
import sys
import tempfile
from pathlib import Path

path = "src/com/ecyrd/jspwiki/util/MailUtil.java"
digests = (
    "ac6560bdafa8385fdc0dafa2ab6c78094fcf143b8bf704a80c3a5ea1d8449270",
    "0663d57cf72674ff9073a8e01eeca68e6e417b1bf960278a667b4392addba0fd",
)


def inputs(root):
    with open("results/ninth-pairs.csv") as f:
        (case,) = (r for r in csv.DictReader(f) if r["issue"] == "JSPWIKI-102")
    snapshots = []
    for field, digest in zip(("parent", "fix"), digests, strict=True):
        data = subprocess.check_output(
            [
                "git",
                "--no-replace-objects",
                "-C",
                root / "ninth/jspwiki.git",
                "cat-file",
                "blob",
                case[field] + ":" + path,
            ]
        )
        assert hashlib.sha256(data).hexdigest() == digest
        snapshots.append(data.decode("latin-1").splitlines())
    old, new = snapshots
    assert [n for n, (a, b) in enumerate(zip(old, new, strict=True), 1) if a != b] == [
        201,
        306,
    ]
    assert "private static boolean useJndi = false;" in old[200]
    assert "useJndi = true;" in old[305]
    assert "if (useJndi)" in old[299] and "log.error( e );" in old[339]
    return snapshots


def simulate(default, write, available, reject):
    flag = default
    out = []
    for call in (1, 2):
        before = flag
        jndi = before and available
        if jndi:
            flag = not write
        out.append(
            f"{call},{int(before)},{int(before)},{'jndi' if jndi else 'local'},{int(reject and not jndi)},{int(flag)}"
        )
    return out


def execute(root):
    sources = inputs(root)
    template = Path("runtime/MailProbe.java.in").read_text()
    out = []
    for default, write in itertools.product((0, 1), repeat=2):
        source = template.replace("@FLAG@", sources[default][200]).replace(
            "@METHOD@", "\n".join(sources[write][292:343])
        )
        with tempfile.TemporaryDirectory() as work:
            program = Path(work) / "MailProbe.java"
            program.write_text(source)
            subprocess.run(
                ["javac", "-proc:none", "-encoding", "UTF-8", "-d", work, program],
                check=True,
            )
            for available, reject in itertools.product((0, 1), repeat=2):
                run = [
                    "java",
                    "-cp",
                    work,
                    "MailProbe",
                    str(bool(available)).lower(),
                    str(bool(reject)).lower(),
                ]
                actual = subprocess.check_output(run, text=True).splitlines()
                assert actual == simulate(default, write, available, reject)
                assert subprocess.check_output(run, text=True).splitlines() == actual
                out.extend(
                    f"{default},{write},{available},{reject},{row}" for row in actual
                )
    assert len(out) == 32
    print(
        "new_default,new_assignment,service_present,local_rejected,call,before,lookups,session,logged,after"
    )
    print("\n".join(out))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    execute(Path(sys.argv[1]))
