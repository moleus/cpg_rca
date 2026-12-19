from pathlib import Path
import subprocess
from collections import Counter
from .data import root
from .report import by_key, save

key = "SQOOP-481"
repo = root / "sqoop.git"


def source(sha, name):
    return subprocess.check_output(
        [
            "git",
            "-C",
            repo,
            "show",
            sha + ":src/java/org/apache/sqoop/" + name + ".java",
        ],
        text=True,
    )


def experiment():
    ref = by_key("eighth-pairs")[key]
    replacement = source(ref["fix"], "util/SqlTypeMap")
    writer = source(ref["parent"], "hive/TableDefWriter")
    assert writer == source(ref["fix"], "hive/TableDefWriter")
    assert "toHiveType(String tableName, String columnName, int sqlType)" in source(
        ref["parent"], "manager/ConnManager"
    )
    consumer = "".join(writer.splitlines(keepends=True)[79:220])
    rows = []
    for rev in ("parent", "fix"):
        folder = root / "column-probe" / rev
        folder.mkdir(parents=True, exist_ok=True)
        manager = source(ref[rev], "manager/SqlManager").splitlines(keepends=True)
        off = int(rev == "fix")
        producer = "".join(manager[171 + off : 232 + off])
        assert producer.startswith("  public Map<String, Integer> getColumnTypes(")
        assert ("new SqlTypeMap<" in producer) == (rev == "fix")
        template = (
            Path("runtime/ColumnProbe.java.in")
            .read_text()
            .replace("@PRODUCER@", producer)
        )
        shift = template.split("@CONSUMER@")[0].count("\n") - 79
        files = {
            "ColumnProbe": template.replace("@CONSUMER@", consumer),
            "SqlTypeMap": replacement,
            "Log": """package org.apache.commons.logging;
public class Log {
    public void debug(String s) {}
    public void warn(String s) {}
    public void error(String s, Throwable... t) {}
}""",
            "LogFactory": """package org.apache.commons.logging;
public class LogFactory {
    public static Log getLog(String s) { return new Log(); }
}""",
        }
        paths = []
        for name, src in files.items():
            f = folder / (name + ".java")
            f.write_text(src)
            paths.append(f)
        subprocess.run(["javac", "-proc:none", "-g", "-d", folder, *paths], check=True)
        runs = [
            subprocess.check_output(["java", "-cp", folder, "ColumnProbe"], text=True)
            for _ in range(3)
        ]
        assert runs[0] == runs[1] == runs[2]
        for line in runs[0].splitlines():
            mode, actual, requested, released, result, site = line.split("\t")
            natural = mode in ("table", "query")
            assert (released == "true") == natural
            checked = (natural and rev == "fix") or mode == "checking"
            assert result == (
                "ok"
                if requested == actual
                else "IllegalArgumentException"
                if checked
                else "NullPointerException"
            )
            if result == "NullPointerException":
                method, pos = site.split("@")
                assert (
                    method == "TableDefWriter.getCreateTableStmt"
                    and int(pos) - shift == 174
                )
                site = method + "@174"
            elif result == "IllegalArgumentException":
                assert site.startswith("SqlTypeMap.get@")
                assert (
                    "throw new IllegalArgumentException"
                    in replacement.splitlines()[int(site.split("@")[1]) - 1]
                )
            rows.append(
                dict(
                    revision=rev,
                    sha=ref[rev],
                    mode=mode,
                    metadata=actual,
                    requested=requested,
                    producer_released=released,
                    result=result,
                    original_site=site,
                )
            )
    assert len(rows) == 48
    save("columns", rows)
    print(Counter((r["revision"], r["mode"], r["result"]) for r in rows))


if __name__ == "__main__":
    experiment()
