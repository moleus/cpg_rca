"""Cross-check frozen targets with javac and executable local witnesses."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
import zipfile

from tree_sitter import Language, Parser
import tree_sitter_java
from plan import SITES, CONTROLS

PARSER = Parser(Language(tree_sitter_java.language()))
# Separate test programs. Never supplied to the graph tools or the compiler oracle.
DRIVERS = {
    "array_of_a_call_assigned": "new Use().run();",
    "caps_class_name": "new Use().run();",
    "chained_generic_result": "new Use<Big>().run(new Big[]{new Big(),new Big(),new Big()});",
    "dollar_name_import": "new Use().run(true);",
    "generic_override": "new Use<Big>().run(new Big(), new Big());",
    "guessed_jdk_type": """try(var f = new java.io.RandomAccessFile("empty","rw")){
        try { new Use().run(f,new byte[0]); } catch(java.io.IOException expected) {}
    }""",
    "jdk_hierarchy": "new Use().run(new Closing(java.io.InputStream.nullInputStream()));",
    "library_field": "".join(f"new Use(new A{i}()).available();" for i in range(1, 7))
    + "new Use(new Use(new A1())).available();",
    "list_remove_type": 'new Use().run(new java.util.ArrayList<>(java.util.List.of("x")),new Text());',
    "private_of_parent": 'new TreeReader().run(java.util.List.of("x").iterator());',
    "private_virtual": "new Dynamic().run();",
    "short_constant": "new Use().run(2);",
    "static_import_field": "new Use().read();",
    "super_with_interface": "new Use().clone();",
    "two_dimensional_array": "new Use().run();",
    "type_variable_bound": "Use.run(new java.util.ArrayList<>());",
}

PROBE = """package p;
class Recorder {
    static final java.util.Deque<String> stack = new java.util.ArrayDeque<>();
    static void enter(String method){
        if(!stack.isEmpty()) System.out.println(stack.peek()+" "+method);
        stack.push(method);
    }
    static void exit(){stack.pop();}
    public static void main(String[] args) throws Exception {
        DRIVER
        if(!stack.isEmpty()) throw new AssertionError();
    }
}
"""


def walk(node):
    yield node
    for child in node.named_children:
        yield from walk(child)


def inspect(path, output, folder):
    data = path.read_bytes()
    rel = path.relative_to(folder)
    root = PARSER.parse(data).root_node
    assert not root.has_error
    sites, edits, declarations = [], [], {}
    for m in walk(root):
        if m.type not in ("method_declaration", "constructor_declaration"):
            continue
        name = (
            m.child_by_field_name("name").text.decode() if m.type == "method_declaration" else "<init>"
        )
        line = m.start_point.row + 1
        key = f"{rel}#{line}#{name}"
        body = m.child_by_field_name("body")
        assert key not in declarations
        declarations[key] = "body" if body else "abstract"
        if not body:
            continue
        for n in walk(body):
            if n.type in ("method_invocation", "explicit_constructor_invocation"):
                sel = (
                    n.child_by_field_name("name").text.decode()
                    if n.type == "method_invocation"
                    else "<init>"
                )
                sites.append((line, n.start_point.row + 1, sel))
            assert n.type not in ("object_creation_expression", "method_reference", "lambda_expression")
        if name != "<init>":
            edits.extend(
                [
                    (body.start_byte + 1, f'Recorder.enter("{key}");try{{'),
                    (body.end_byte - 1, "}finally{Recorder.exit();}"),
                ]
            )
    if folder.name in SITES:
        for i, insert in sorted(edits, reverse=True):
            data = data[:i] + insert.encode() + data[i:]
        (output / path.name).write_bytes(data)
    return declarations, sites


def compile_run(directory, main, *args):
    sp.run(
        [
            "java",
            "-m",
            "jdk.compiler/com.sun.tools.javac.Main",
            "-proc:none",
            "-d",
            ".",
            *sorted(directory.glob("*.java")),
        ],
        cwd=directory,
        check=True,
    )
    return sp.check_output(["java", "-cp", ".", main, *args], cwd=directory, text=True)


def check(w):
    base = w / "input/experiments/2026-12-31/v-unbiased-upstream"
    rows = sp.check_output(["java", base / "Oracle.java", w / "src"], text=True)
    (w / "compiler.tsv").write_text(rows)
    all_cases = SITES | CONTROLS
    assert set(all_cases) == {d.name for d in (w / "src").iterdir()}
    assert set(DRIVERS) == set(SITES)
    audit = Counter()
    manifest = {}
    blobs = {}
    for case, fixed in all_cases.items():
        folder = w / "src" / case
        temp = w / "witness" / case
        temp.mkdir(parents=True, exist_ok=True)
        methods, sites, files = {}, [], []
        for f in sorted(folder.rglob("*.java")):
            decl, calls = inspect(f, temp, folder)
            methods.update(decl)
            sites.extend(calls)
            digest = hashlib.sha256(f.read_bytes()).hexdigest()
            files.append([str(f.relative_to(folder)), digest])
            blobs[digest] = f.read_bytes()
        assert Counter(sites) == Counter(x[:3] for x in fixed)
        assert len(set(sites)) == len(sites)
        records = [r.split("\t") for r in rows.splitlines() if r.startswith(case + "\t")]
        assert {r[2]: r[3] for r in records if r[1] == "M"} == methods
        bodies = [k for k, kind in methods.items() if kind == "body"]

        def resolve(line, selector=None):
            (key,) = [
                k
                for k in bodies
                if k.split("#")[1] == str(line) and (selector is None or k.split("#")[2] == selector)
            ]
            return key

        dispatch = [(resolve(u), i, name, [resolve(v, name) for v in vs]) for u, i, name, vs in fixed]
        assert len({(u, name) for u, i, name, vs in dispatch}) == len(dispatch)
        # Compare per-call target sets as a multiset within the caller. Distinct
        # selectors make positive sets disjoint. Empty sets count too.
        assert Counter((u, tuple(sorted(vs))) for u, i, name, vs in dispatch) == Counter(
            (r[2], tuple(sorted(filter(None, r[5].split(","))))) for r in records if r[1] == "C"
        )
        edges = {(u, v) for u, _, _, vs in dispatch for v in vs}
        assert len(edges) == sum(len(vs) for *_, vs in dispatch)
        if case in SITES:
            (temp / "Recorder.java").write_text(PROBE.replace("DRIVER", DRIVERS[case]))
            observed = set(tuple(r.split()) for r in compile_run(temp, "p.Recorder").splitlines())
            audit.update(
                cases=1,
                sites=len(sites),
                unique_pairs=len(edges),
                seen=len(observed),
                witness_outside_plan=len(observed - edges),
                plan_not_witnessed=len(edges - observed),
                self_pairs=sum(u == v for u, v in edges),
                single_deletions_detected=sum(observed - (edges - {e}) == {e} for e in edges),
            )
            assert observed == edges, (case, observed - edges, edges - observed)
            # Each individual deletion must be exposed as an omitted edge.
            assert all(observed - (edges - {e}) == {e} for e in edges)
        else:
            (temp / "Witness.java").write_bytes((base / "Witness.java").read_bytes())
            (temp / "Probe.java").write_bytes((folder / "Probe.java").read_bytes())
            compile_run(temp, "Witness", str(int(case == "with_abstract")))
        manifest[case] = dict(methods=methods, sites=dispatch, files=files)
        print(case, len(sites), len(edges), flush=True)
    (w / "oracle.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n")
    audit.update(controls=len(CONTROLS))
    (w / "audit.json").write_text(json.dumps(audit, sort_keys=True) + "\n")
    # A local, deterministic loader input for this experiment only. No trace data.
    with zipfile.ZipFile(w / "mre.zip", "w") as archive:
        for digest, data in sorted(blobs.items()):
            archive.writestr(zipfile.ZipInfo("blobs/" + digest), data)
        for case, info in sorted(manifest.items()):
            keys = sorted(info["methods"])
            indices = [[keys.index(u), keys.index(v)] for u, _, _, vs in info["sites"] for v in vs]
            fixture = dict(
                methods=[[p, int(i), n] for p, i, n in (k.split("#") for k in keys)],
                stack=[],
                truth=[],
                trigger=["", ""],
                ran=list(range(len(keys))),
                files=info["files"],
                edges=sorted(indices),
            )
            archive.writestr(
                zipfile.ZipInfo("bugs/" + case + ".json"), json.dumps(fixture, sort_keys=True)
            )


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
