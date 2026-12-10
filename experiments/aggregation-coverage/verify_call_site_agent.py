"""Compile the probe and check invocation counts with the JVM verifier enabled."""

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import selectors
import socket
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
EXPORT = "java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED"
CALLER = "org/opensearch/search/aggregations/fixture/CallSiteFixture"


def command(args):
    result = subprocess.run(args, text=True, capture_output=True, timeout=60, check=False)
    if result.returncode:
        raise RuntimeError(f"Command failed: {args}\n{result.stdout}\n{result.stderr}")
    return result


def read_line(process):
    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        if not selector.select(timeout=15):
            raise RuntimeError("The fixture did not reply within 15 seconds")
    line = process.stdout.readline().strip()
    if not line:
        raise RuntimeError(f"Fixture stopped: {process.stderr.read()}")
    return line


def snapshot(port):
    with socket.create_connection(("127.0.0.1", port), timeout=15) as stream:
        raw = stream.makefile("r", encoding="utf-8").read()
    lines = raw.splitlines()
    assert lines[0].startswith("callsites\t") and lines[-1] == "end", raw
    registered = int(lines[0].split("\t")[1])
    rows = {}
    errors = []
    for line in lines[1:-1]:
        count, key = line.split("\t", 1)
        if count == "error":
            errors.append(key)
            continue
        assert key not in rows, f"Duplicate call-site key: {key}"
        assert int(count) > 0, line
        rows[key] = int(count)
    return registered, rows, errors


@contextmanager
def fixture(java, jar, classes, capacity=262144):
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    args = [java, "-Xverify:all", "--add-exports=" + EXPORT,
            f"-javaagent:{jar}=port={port},capacity={capacity}",
            "-cp", str(classes), CALLER.replace("/", "."), str(classes)]
    process = subprocess.Popen(args, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, bufsize=1)
    try:
        assert read_line(process) == "READY"
        yield process, port
        process.stdin.write("quit\n")
        process.stdin.flush()
        assert process.wait(timeout=15) == 0, process.stderr.read()
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=15)
        process.stdin.close()
        process.stdout.close()
        process.stderr.close()


def send(process, request, expected):
    process.stdin.write(request + "\n")
    process.stdin.flush()
    assert read_line(process) == expected


def records(rows):
    return [(json.loads(key), count) for key, count in rows.items()]


def verify(java, jar, classes):
    with fixture(java, jar, classes) as (process, port):
        assert not snapshot(port)[2]
        send(process, "run", "value=42")
        registered, first, errors = snapshot(port)
        assert registered > 20 and not errors, errors
        first_records = records(first)
        opcodes = {site["opcode"] for site, count in first_records}
        assert opcodes == {"INVOKESTATIC", "INVOKESPECIAL", "INVOKEVIRTUAL", "INVOKEINTERFACE", "INVOKEDYNAMIC"}, opcodes
        exercise = [(site, count) for site, count in first_records if site["caller"] == CALLER + "#exercise()Ljava/lang/String;"]
        assert exercise and all(count == 1 for site, count in exercise), exercise
        repeated = [site for site, count in exercise if site["callee"] == CALLER + "#identity(I)I"]
        assert len(repeated) == 2 and repeated[0]["line"] == repeated[1]["line"], repeated
        assert repeated[0]["ordinal"] != repeated[1]["ordinal"], repeated
        recursive = [(site, count) for site, count in first_records
                     if site["caller"] == CALLER + "#recurse(I)I" and site["callee"] == CALLER + "#recurse(I)I"]
        assert len(recursive) == 1 and recursive[0][1] == 3, recursive
        failures = [(site, count) for site, count in exercise if site["callee"] == CALLER + "#throwFailure()V"]
        assert len(failures) == 1 and failures[0][1] == 1, failures
        assert all(site["source"] == "CallSiteFixture.java" and site["line"] > 0 for site, count in first_records)
        assert all("bootstrap" in site for site, count in first_records if site["opcode"] == "INVOKEDYNAMIC")
        assert snapshot(port)[1:] == ({}, []), "A snapshot must reset all counters"
        send(process, "run", "value=42")
        second = snapshot(port)
        assert second[0] == registered and second[1] == first and not second[2], "Repeated calls must have stable IDs and counts"
        send(process, "parallel", "PARALLEL")
        concurrent = snapshot(port)
        worker = [(site, count) for site, count in records(concurrent[1])
                  if site["caller"] == CALLER + "#worker(I)V" and site["callee"] == CALLER + "#leaf()V"]
        assert len(worker) == 1 and worker[0][1] == 4000, worker
        send(process, "isolate", "17")
        isolated = snapshot(port)
        assert not any("IsolatedFixture#" in site["caller"] for site, count in records(isolated[1]))
        send(process, "outside", "19")
        outside = snapshot(port)
        assert not any("OutsideFixture#" in site["caller"] for site, count in records(outside[1]))
        send(process, "nodebug", "23")
        no_debug = [(site, count) for site, count in records(snapshot(port)[1]) if "NoDebugFixture#run()I" in site["caller"]]
        assert len(no_debug) == 1 and no_debug[0][0]["source"] is None and no_debug[0][0]["line"] == -1, no_debug
    with fixture(java, jar, classes, capacity=1) as (process, port):
        registered, rows, errors = snapshot(port)
        assert errors and any("capacity=1" in error for error in errors), errors
        assert registered <= 1, "A failed transform must not publish partial site IDs"
        send(process, "run", "value=42")
        assert snapshot(port)[2], "Instrumentation errors must remain visible after reset"
    return registered


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--java", default="java")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="call-site-check-") as temporary:
        work = Path(temporary)
        agent = work / "agent"
        classes = work / "classes"
        agent.mkdir()
        classes.mkdir()
        javac = [args.java, "-m", "jdk.compiler/com.sun.tools.javac.Main"]
        command([*javac, "--add-exports", EXPORT, "-d", str(agent), str(HERE / "CallSiteAgent.java")])
        manifest = work / "MANIFEST.MF"
        manifest.write_text("Premain-Class: rca.CallSiteAgent\n", encoding="utf-8")
        jar = work / "callsite-agent.jar"
        command([args.java, "-m", "jdk.jartool/sun.tools.jar.Main", "cfm", str(jar), str(manifest), "-C", str(agent), "."])
        command([*javac, "-source", "11", "-target", "11", "-g", "-d", str(classes),
                 *(str(path) for path in sorted((HERE / "fixtures").glob("*.java")))])
        command([*javac, "-source", "11", "-target", "11", "-g:none", "-d", str(classes), str(HERE / "fixtures/NoDebugFixture.java")])
        verify(args.java, jar, classes)
        print("Call-site agent checks passed: JVM verification, all invocation opcodes, wide arguments, constructors,")
        print("same-line sites, recursion, throwing calls, reset, concurrency, loader and package filters, missing debug data, capacity errors.")


if __name__ == "__main__":
    main()
