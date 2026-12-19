import subprocess, json, re
from .data import root
from .report import by_key, save
from .variables import build, identity

classes = [
    "KeyGenerator",
    "BuiltinKeyGenerator",
    "CustomKeyGenerator",
    "SimpleKeyGenerator",
    "TypedProperties",
    "KeyGeneratorInterface",
    "SparkKeyGeneratorInterface",
]


def standins(dest):
    def stub(name, code):
        pkg, short = name.rsplit(".", 1)
        (dest / (short + ".java")).write_text(
            "package " + pkg + "; public " + code + "\n"
        )

    h = "org.apache.hudi."
    k = h + "keygen."
    stub("org.apache.avro.generic.GenericRecord", "interface GenericRecord {}")
    stub(
        "org.apache.spark.sql.Row",
        "interface Row { org.apache.spark.sql.types.StructType schema(); }",
    )
    stub(
        "org.apache.spark.sql.types.StructType",
        "class StructType { public StructType getFieldIndex(String key){throw new AssertionError();} public boolean isDefined(){throw new AssertionError();} public Integer get(){throw new AssertionError();} }",
    )
    stub("scala.Function1", "interface Function1<A,B>{B apply(A a);}")
    stub(h + "ApiMaturityLevel", "enum ApiMaturityLevel { STABLE, EVOLVING }")
    for t in ["PublicAPIClass", "PublicAPIMethod"]:
        stub(h + t, "@interface " + t + " { ApiMaturityLevel maturity(); }")
    stub(
        h + "AvroConversionHelper",
        "class AvroConversionHelper { public static scala.Function1<Object,Object> createConverterToAvro(Object... a){throw new AssertionError();} }",
    )
    stub(
        h + "common.model.HoodieKey",
        "record HoodieKey(String getRecordKey,String getPartitionPath) {}",
    )
    for t in ("HoodieDeltaStreamerException", "HoodieKeyException"):
        stub(
            h + "exception." + t,
            "class "
            + t
            + " extends RuntimeException { public "
            + t
            + "(String s){super(s);} }",
        )
    stub(
        h + "common.util.Option",
        "record Option<T>(T get) { public static <T> Option<T> empty(){return new Option<>(null);} public static <T> Option<T> of(T v){return new Option<>(v);} public boolean isPresent(){return get!=null;} }",
    )
    props = {
        "RECORDKEY_FIELD_OPT_KEY": "record",
        "PARTITIONPATH_FIELD_OPT_KEY": "partition",
        "URL_ENCODE_PARTITIONING_OPT_KEY": "encode",
        "DEFAULT_URL_ENCODE_PARTITIONING_OPT_VAL": "false",
        "HIVE_STYLE_PARTITIONING_OPT_KEY": "hive",
        "DEFAULT_HIVE_STYLE_PARTITIONING_OPT_VAL": "false",
    }
    stub(
        h + "DataSourceWriteOptions",
        "class DataSourceWriteOptions {"
        + "".join(
            " public static String " + name + '(){return "' + value + '";}'
            for name, value in props.items()
        )
        + "}",
    )
    stub(
        k + "KeyGenUtils",
        "class KeyGenUtils { static String getRecordKey(Object r,String field){return field;} static String getPartitionPath(Object... a){throw new AssertionError();} }",
    )
    stub(
        k + "RowKeyGeneratorHelper",
        "class RowKeyGeneratorHelper { static java.util.List<Integer> getNestedFieldIndices(Object... a){throw new AssertionError();} static String getRecordKeyFromRow(Object... a){throw new AssertionError();} static String getPartitionPathFromRow(Object... a){throw new AssertionError();} }",
    )
    for t in ("ComplexKeyGenerator", "TimestampBasedKeyGenerator"):
        throws = " throws java.io.IOException" if t.startswith("Timestamp") else ""
        stub(
            k + t,
            "class "
            + t
            + " { "
            + t
            + "(Object... a)"
            + throws
            + "{throw new AssertionError();} String getPartitionPath(Object a){throw new AssertionError();} String getRecordKey(Object a){throw new AssertionError();} }",
        )


def source(pair, revision, dest):
    def git(*args):
        return subprocess.check_output(["git", "-C", root / "hudi.git", *args])

    sha = pair[revision]
    files = git("ls-tree", "-r", "--name-only", sha).decode().splitlines()
    for c in classes:
        (p,) = [
            s
            for s in files
            if s.endswith("/" + c + ".java") and "/src/main/java/org/apache/hudi/" in s
        ]
        (dest / (c + ".java")).write_bytes(git("show", sha + ":" + p))
    standins(dest)
    subprocess.run(
        [
            "javac",
            "-proc:none",
            "-g",
            "-d",
            dest,
            *sorted(dest.glob("*.java")),
            "runtime/KeyProbe.java",
        ],
        check=True,
    )


def main():
    key = "HUDI-1200"
    pair = by_key("seventh-pairs")[key]
    (desc,) = [
        item["fields"]["description"]
        for p in (root / "seventh/jira/HUDI").glob("*.json")
        for item in json.loads(p.read_bytes())["issues"]
        if item["key"] == key
    ]
    report = "/".join(
        file + "@" + line
        for file, line in re.findall(r"\((\w+KeyGenerator\.java):(\d+)\)", desc)[:3]
    )
    assert (
        report
        == "SimpleKeyGenerator.java@35/CustomKeyGenerator.java@128/BuiltinKeyGenerator.java@75"
    )
    out = []
    for rev in ("parent", "fix"):
        dest = root / "transient" / rev
        dest.mkdir(exist_ok=True, parents=True)
        source(pair, rev, dest)
        g = build(dest, root / "vars")
        assert g.errors == 0
        start = g.locate(file="KeyGenerator.java", kind="write", line=48, name="config")
        read = g.locate(
            file="CustomKeyGenerator.java",
            kind="read",
            line=129 if rev == "parent" else 128,
            name="config",
        )
        assert g.nodes[read].declaration == g.nodes[start].declaration
        end = g.locate(
            file="SimpleKeyGenerator.java",
            kind="read",
            line=35,
            column=17,
            name="props",
        )
        path = g.search([start], identity)[end]
        assert read in [i for i, r in path] and {"load", "store", "argument"} <= {
            r for i, r in path
        }

        def label(i):
            n = g.nodes[i]
            return f"{n.file}@{n.line}.{n.column}/{n.kind}/{n.name}"

        witness = label(start) + "".join(" -" + r + "-> " + label(i) for i, r in path)
        runs = [
            subprocess.check_output(
                ["java", "-cp", dest, "org.apache.hudi.keygen.KeyProbe"], text=True
            )
            for i in range(3)
        ]
        assert runs[0] == runs[1] == runs[2]
        for line in runs[0].splitlines():
            mode, in_stream, missing, shared, after, status, stack = line.split("\t")
            copied = mode in ("roundtrip", "twice", "restore")
            null = rev == "parent" and copied
            broken = (null and mode != "restore") or mode == "erase"
            assert [v == "true" for v in (in_stream, missing, shared, after)] == [
                rev == "fix",
                null,
                not copied,
                broken,
            ]
            assert status == ("NPE" if broken else "ok")
            assert stack == (
                (report.replace("@128", "@129") if rev == "parent" else report)
                if broken
                else ""
            )
            out.append(
                dict(
                    revision=rev,
                    sha=pair[rev],
                    mode=mode,
                    in_stream=in_stream,
                    missing=missing,
                    shared=shared,
                    after=after,
                    status=status,
                    stack=stack,
                    reported=report,
                    static_path=witness,
                )
            )
    assert len(out) == 12
    save("transient", out)


if __name__ == "__main__":
    main()
