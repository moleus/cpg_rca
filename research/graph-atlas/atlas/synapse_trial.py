"""Replay only reviewed Java branches with in-memory collaborators and synthetic inputs."""

import csv
import hashlib
import itertools
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from whole.stored_graphs import read, sha, write

OUT = Path("whole/results/synapse-trial")
PACKAGE = "java/modules/core/src/main/java/org/apache/synapse/"
MEDIATOR = "89f9026591a369245f0326e0bd0513615fac3cc2"
TARGETS = ("ff5611da3ad94ba79d1ceccb44848782ef835072", "5f049b7024150d90bc9ef5037ced2091b8eacb18")
HOOKS = ("79f40c56d5bc72af40e18867d3ad01d68d3e4688", "1e4a752f6720c484914475922346b4d7f767c8d6")


def load(repo, rev, name, oid, package=PACKAGE):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])

    assert git("rev-parse", rev + ":" + package + name + ".java").strip().decode() == oid
    data = git("cat-file", "blob", oid)
    assert hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == oid
    return data.decode().splitlines()


def branch(lines, start, end):
    selected = lines[start - 1:end]
    assert selected[0].strip().startswith("} else if (")
    selected[0] = selected[0].replace("} else if (", "if (", 1)
    assert selected[-1].strip().startswith("}")
    selected[-1] = "        }"
    return selected


def materialize(repo, revision):
    pairs = {r["issue"]: r[revision] for r in read(Path("results/eleventh-pairs.csv"))}
    i = int(revision == "fix")
    path = "mediators/elementary/"
    mediator = load(repo, pairs["SYNAPSE-887"], path + "EnrichMediator", MEDIATOR)
    target = load(repo, pairs["SYNAPSE-887"], path + "Target", TARGETS[i])
    controller = load(repo, pairs["SYNAPSE-692"], "Axis2SynapseController", HOOKS[i])
    lo = 139 if i else 137
    hi = 159 if i else 140
    offset = 2 * i
    helper = 19 * i
    render = {
        "CONSTANT": [target[63 + offset]],
        "INSERT": target[69 + offset:71 + offset] + branch(target, lo, hi) + [target[hi]],
        "CHILD": [target[142 + helper]] + branch(target, 159 + helper, 165 + helper) + [target[171 + helper]],
        "MEDIATE": mediator[68:95],
        "HOOK": controller[576:587],
    }
    template = Path("runtime/SynapseTrial.java.in").read_text()
    for name, lines in render.items():
        marker = "@@" + name + "@@"
        assert template.count(marker) == 1
        template = template.replace(marker, "\n".join(lines))
    assert "@@" not in template
    return template.encode()


def execute(data, scratch, name="SynapseTrial"):
    with tempfile.TemporaryDirectory(dir=scratch) as root:
        path = Path(root) / (name + ".java")
        path.write_bytes(data)
        java = ["java", "-XX:ActiveProcessorCount=1", "-Xmx192m"]
        subprocess.run(java + ["-m", "jdk.compiler/com.sun.tools.javac.Main", "-proc:none",
                               "-d", root, str(path)], cwd=root, check=True, timeout=60)
        return subprocess.check_output(java + ["-ea", "-cp", root, name], cwd=root, timeout=30)


def validate(revision, output):
    fixed = revision == "fix"
    properties, managers = [], []
    expected = set(itertools.product(("false", "true"), ("false", "true"), ("child", "replace"), ("1", "2")))
    remaining = {-1, 0, 1}
    for kind, *args in csv.reader(output.decode().splitlines()):
        if kind == "property":
            exists, same, action, n, trace, result, children, messages = args
            expected.remove((exists, same, action, n))
            key = "A" if same == "true" else "B"
            old = exists == "true"
            mutate = fixed and old and key == "A" and action == "child"
            accesses = (["write-A"] if old else []) + (["read-" + key] if fixed else []) + ["write-" + key]
            assert trace == " ".join(accesses)
            assert result == ("same" if mutate else "list" if key == "A" else "same" if old else "missing")
            assert int(children) == (int(n) if mutate else 0)
            assert messages == "Start : Enrich mediator|End : Enrich mediator"
            properties.append({"revision": revision, "present": exists, "same": same, "action": action,
                               "n": n, "trace": trace, "readback": result, "children": children,
                               "messages_sha256": sha(messages.encode())})
        else:
            assert kind == "manager"
            state, reused, inits, writes, enabled = args
            prior = int(state)
            remaining.remove(prior)
            assert reused == str(prior >= 0).lower() and int(inits) == int(prior < 0)
            assert int(writes) == int(fixed or prior < 0)
            assert enabled == str(not fixed and prior == 1).lower()
            managers.append({"revision": revision, "prior": prior, "reused": reused,
                             "initializations": inits, "writes": writes, "enabled": enabled})
    assert not expected and not remaining
    return properties, managers


def main(repo, scratch):
    assert __debug__
    os.environ.update(GIT_NO_LAZY_FETCH="1", GIT_NO_REPLACE_OBJECTS="1")
    rows, properties, managers = [], [], []
    for revision in ("parent", "fix"):
        data = materialize(Path(repo), revision)
        output = execute(data, Path(scratch).resolve())
        assert execute(data, Path(scratch).resolve()) == output
        p, m = validate(revision, output)
        rows.append({"revision": revision, "source": sha(data), "output": sha(output), "runs": 2})
        properties.extend(p)
        managers.extend(m)
    write(OUT / "properties.csv", properties)
    write(OUT / "managers.csv", managers)
    write(OUT / "replay.csv", rows)


if __name__ == "__main__":
    main(*sys.argv[1:])
