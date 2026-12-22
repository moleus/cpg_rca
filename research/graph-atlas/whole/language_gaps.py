"""Path-only inventory of every remaining regular file in intake 19."""
from collections import defaultdict, Counter
import hashlib
from pathlib import Path
import re
import sys

from whole.language_check import read, write
from whole.language_inventory import entries, extension, TEST
from whole.native_sources import cases

# Hints describe suffixes, never proof of a file's contents or purpose.
HINTS = {
    "checksum sidecar": "sha1 sha256 sha512 md5", "VCS metadata": "gitignore cvsignore gitmodules gitattributes",
    "Cocoon map candidate": "xmap", "dictionary data": "dic aff", "failure fixture candidate": "wrong good",
    "markup entity": "ent", "Apache documentation candidate": "apt", "metadata": "props mf meta launch",
    "schema candidate": "schema fbs", "diagram": "dot", "Java template candidate": "java-tmpl jamon",
    "SQL command candidate": "obey", "Delphi": "dpr", "JX template candidate": "jx",
    "Java by case": "java", "Windows resource": "rc mc", "Office": "pptx docx xlsx",
    "C#": "cs csx", "C/C++ include candidate": "inl ipp tpp tcc h++ c++ cp cu cuh",
    "assembly candidate": "s asm", "Korn shell": "ksh", "shell": "bash zsh csh fish",
    "Windows shell": "bat cmd ps1", "Perl": "pm t psgi", "Python/Cython": "pyi pyx pxd pxi pyw",
    "JS module": "mjs cjs", "CoffeeScript": "coffee", "Ruby": "rake gemspec ru", "Gradle": "gradle",
    "Java template": "jsp jspx tag tagx", "Java Web": "jsf xsp", "Velocity": "vm vtl", "template": "tmpl tpl template ftl mustache erb",
    "Thrift": "thrift", "Protocol Buffers": "proto", "Avro": "avsc avdl avpr", "IDL": "idl",
    "SQL dialect": "ddl dml psql plsql sqlplus q", "R": "r rmd", "R documentation": "rd",
    "AWK": "awk", "Haxe": "hx", "D or dependencies": "d", "Erlang": "erl hrl", "Dart": "dart",
    "Pascal": "pas pp", "Swift": "swift", "ActionScript": "as", "Lua": "lua", "Fortran": "f f90 f95 for",
    "CMake": "cmake", "Make": "mak mk gmk am m4", "autotools": "ac", "parser generator": "y yy ypp l lex yacc g g4 jj jjt jflex flex",
    "Clojure": "cljc edn", "OCaml": "ml mli", "Haskell": "hs lhs", "F#": "fs fsx",
    "Visual Basic": "vb vbs", "Elixir": "ex exs", "Tcl": "tcl", "Docker": "dockerfile",
    "XSLT": "xsl xslt", "XQuery": "xq xquery", "Jupyter": "ipynb", "Erlang script": "escript",
    "web styling": "css scss less sass", "markup": "xml html htm shtml xhtml xsd dtd svg",
    "text or docs": "txt md markdown rst adoc asciidoc log pod pdf rtf",
    "data or config": "json jsonl yaml yml properties conf config cfg prefs ini toml csv tsv parquet xconf",
    "archive or binary": "jar zip gz bz2 tgz xz war tar dll exe class so o obj lib bin png jpg jpeg ico bmp gif ttf woff",
    "build metadata": "sln vcxproj csproj vcproj iml dsp dsw filters hxml", "generated input": "in",
    "reference output candidate": "exp expected out known gold golden ref ans",
}
SUFFIX = {"."+s.lower(): kind for kind, values in HINTS.items() for s in values.split()}
SPECIAL = {"makefile": "Make", "gnumakefile": "Make", "cmakelists.txt": "CMake",
           "dockerfile": "Docker", "jenkinsfile": "Groovy candidate", "rakefile": "Ruby",
           "gemfile": "Ruby", "vagrantfile": "Ruby", "build": "build candidate", "configure": "shell candidate",
           "gradlew": "Gradle launcher", "mvnw": "Maven launcher", "runregr": "regression driver candidate",
           "readme": "text or docs", "notice": "text or docs", "license": "text or docs"}
REGRESSION = re.compile(rb"(^|/)(?:test|expected|testcase)\d+([./_-]|$)|(^|/)(?:regress(?:ion)?|runregr|tests?|fixtures?)(?:/|$)", re.I)


def hint(path):
    name = path.rsplit(b"/", 1)[-1].lower().decode("utf-8", "replace")
    ext = extension(path)
    if name in SPECIAL:
        return SPECIAL[name]
    if ext == "(none)" and REGRESSION.search(path):
        return "extensionless test candidate"
    if ext in (".in", ".template", ".tmpl", ".example"):
        nested = extension(path.rsplit(b".", 1)[0])
        if nested in SUFFIX or nested in (".java", ".py", ".cpp", ".c", ".h", ".sh", ".js", ".sql"):
            return "template "+nested
    return SUFFIX.get(ext, "unclassified")


def gaps(mirrors, out):
    counts = defaultdict(Counter)
    blobs, projects = defaultdict(set), defaultdict(set)
    panel = []
    for row in cases("all"):
        digest = hashlib.sha256()
        stats = Counter()
        for fid, oid, path, group in entries(mirrors, row):
            if group != "other":
                continue
            suffix = extension(path)
            if not re.fullmatch(r"\.[a-z0-9+_#-]{1,28}|\(none\)", suffix):
                suffix = "opaque-" + hashlib.sha256(suffix.encode()).hexdigest()[:16]
            tag = hint(path)
            pair = suffix, tag
            test = int(bool(TEST.search(path)))
            regression = int(bool(REGRESSION.search(path)))
            flags = dict(files=1, test_paths=test, regression=regression, either=int(test or regression))
            stats.update(flags)
            counts[pair].update(flags)
            blobs[pair].add(oid)
            projects[pair].add(row["repo"])
            if tag == "unclassified":
                stats["unclassified"] += 1
            digest.update(f"{fid}\t{oid}\t{path.hex()}\t{suffix}\t{tag}\t{test}\t{regression}\n".encode())
        assert stats["files"] == int(row["other"])
        panel.append(dict(issue=row["issue"], files=stats["files"], test_paths=stats["test_paths"],
                          regression=stats["regression"], either=stats["either"],
                          unclassified=stats["unclassified"], digest=digest.hexdigest()))
    detail = [dict(suffix=k[0], hint=k[1], **counts[k], blobs=len(blobs[k]), projects=len(projects[k]))
              for k in sorted(counts, key=lambda x: (-counts[x]["files"], x))]
    assert sum(x["files"] for x in detail) == sum(x["files"] for x in panel) == 108309
    write(out / "gaps.csv", detail)
    write(out / "gap-cases.csv", panel)
    print("suffixes", len({x["suffix"] for x in detail}), "unclassified", sum(x["unclassified"] for x in panel))


def diagnostic(folder):
    groups = defaultdict(list)
    repos = {r["issue"]:r["repo"] for r in cases("all")}
    for label in ("native", "other"):
        for r in read(folder / (label+"-files.csv.xz")):
            for project in ("ALL", repos[r["issue"]]):
                groups[project, r["grammar"]].append(r)
    data = []
    for (repo, lang), records in sorted(groups.items()):
        flagged = [r for r in records if int(r["diagnostics"])]
        data.append(dict(repo=repo, grammar=lang, views=len(records), diagnostic_views=len(flagged),
                         blobs=len({r["blob"] for r in records}), diagnostic_blobs=len({r["blob"] for r in flagged}),
                         test_paths=sum(int(r["test"]) for r in records),
                         test_diagnostics=sum(int(r["test"]) for r in flagged)))
    write(folder / "diagnostics.csv", data)


if __name__ == "__main__":
    assert __debug__
    gaps(Path(sys.argv[1]), Path(sys.argv[2]))
    diagnostic(Path(sys.argv[2]))
