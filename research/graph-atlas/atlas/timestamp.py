import hashlib, re, subprocess
from pathlib import Path
from .data import root
from .report import by_key, save


def extract(source, pattern):
    found = re.findall(pattern, source, re.M | re.S)
    assert len(found) == 1, pattern
    return found[0]


def probe():
    pair = by_key("sixth-pairs")["OFBIZ-2139"]
    rows = []
    pair["report_ancestor"] = by_key("drift")["OFBIZ-2139"]["report_ancestor"]
    for rev in ("report_ancestor", "parent", "fix"):
        old = rev == "report_ancestor"
        base = (
            "framework/base/src/org/ofbiz/base/"
            if old
            else "framework/base/src/main/java/org/apache/ofbiz/base/"
        )

        def get(suffix):
            return subprocess.check_output(
                [
                    "git",
                    "-C",
                    root / "ofbiz-framework.git",
                    "show",
                    pair[rev] + ":" + base + suffix + ".java",
                ],
                text=True,
            )

        dates = get("util/UtilDateTime")
        if old:
            empty = ""
            fmt = "\n".join(
                extract(dates, pattern)
                for pattern in [
                    r'^    public static final String DATE_TIME_FORMAT = "[^"]+";',
                    r"^    public static DateFormat toDateTimeFormat\(String .*?^    }",
                ]
            )
            method = extract(
                get("util/ObjectType"),
                r'\} else if \("Timestamp".equals\(type\) \|\| "java.sql.Timestamp".equals\(type\)\) \{\n(                DateFormat df = null;.*?^                \})\n            \} else if \("List"',
            )
            wrapped = (
                """static class GeneralException extends ConversionException {
                GeneralException(String message, Exception cause) { super(cause); }
            }
            public Timestamp convert(String str, Locale locale, TimeZone timeZone, String format) throws ConversionException {
                String type = "java.sql.Timestamp";
                if (str.length() == 0) return null;
            """
                + method
                + "\n}"
            )
        else:
            empty = extract(
                get("util/UtilValidate"),
                r"^    public static boolean isEmpty\(CharSequence c\).*?^    }",
            )
            fmt = "\n".join(
                extract(dates, pattern)
                for pattern in [
                    r'^    private static final String DATE_TIME_FORMAT = "[^"]+";',
                    r"^    public static String getDateTimeFormat\(\).*?^    }",
                    r"^    public static DateFormat toDateTimeFormat\(String .*?^    }",
                ]
            )
            method = extract(
                get("conversion/DateTimeConverters"),
                r"^        public java.sql.Timestamp convert\(String obj, Locale .*?^        }",
            )
            wrapped = method
        src = (
            Path("runtime/TimestampProbe.java.in")
            .read_text()
            .replace("@EMPTY@", empty)
            .replace("@FORMAT@", fmt)
            .replace("@CONVERT@", wrapped)
        )
        dest = root / "timestamp-probe" / rev
        dest.mkdir(exist_ok=True, parents=True)
        path = dest / "TimestampProbe.java"
        path.write_text(src)
        subprocess.run(["javac", "-proc:none", "-d", dest, path], check=True)
        samples = [
            subprocess.check_output(
                ["java", "-Xmx48m", "-cp", dest, "TimestampProbe"],
                timeout=10,
                text=True,
            )
            for _ in range(3)
        ]
        assert len(set(samples)) == 1
        for line in samples[0].splitlines():
            zone, mode, value = line.split(",")
            expected = "ParseException"
            if mode == "blank" and not old:
                expected = "null"
            if mode in ("sql", "day"):
                expected = (
                    "2009-01-15T00:00:00Z" if zone == "UTC" else "2009-01-14T21:00:00Z"
                )
            if mode in ("utc", "offset") and rev == "fix":
                expected = "2009-01-15T00:00:00Z"
            assert value == expected, (rev, zone, mode, value)
            rows.append(
                dict(
                    revision=rev,
                    zone=zone,
                    mode=mode,
                    observed=value,
                    runs=len(samples),
                    method_sha256=hashlib.sha256(method.encode()).hexdigest(),
                )
            )
    assert len(rows) == 42
    save("timestamp", rows)


if __name__ == "__main__":
    probe()
